package kr.comwhal.mobile

import android.os.Bundle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import android.graphics.BitmapFactory
import kotlinx.coroutines.*
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.serialization.json.Json
import java.time.*

class MainActivity:ComponentActivity(){
    val store by lazy { Store(this) }
    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val colors=if(isSystemInDarkTheme()) darkColorScheme(primary=Color(0xff89ddba),
                background=Color(0xff101c19),surface=Color(0xff101c19),onPrimary=Color(0xff003929),secondaryContainer=Color(0xff214d40))
            else lightColorScheme(primary=Color(0xff006348),background=Color(0xfff7faf6),
                surface=Color(0xfff7faf6),secondaryContainer=Color(0xffd7f1e4),outlineVariant=Color(0xffc5d7cc))
            MaterialTheme(colorScheme=colors) {
                Surface(Modifier.fillMaxSize()) { Tutor() }
            }
        }
    }
    override fun onDestroy() { store.close(); super.onDestroy() }

    @Composable fun Tutor(){
        var page by rememberSaveable { mutableStateOf("홈") }
        var sid by rememberSaveable { mutableStateOf("") }
        val rules=remember { Json.decodeFromString<Rules>(assets.open("rules.json").bufferedReader().use{it.readText()}) }
        var history by remember { mutableStateOf(store.all().map { row->
            row.expire(System.currentTimeMillis()).also { if(it!=row)store.save(it) }
        }) }
        val pending=history.firstOrNull{it.exam && !it.done}
        var now by remember { mutableLongStateOf(System.currentTimeMillis()) }
        var dialog by rememberSaveable { mutableStateOf("") }
        val bank=remember { Json.decodeFromString<Pack>(assets.open("base.json").bufferedReader().use{it.readText()}).items }
        var personal by remember { mutableStateOf(store.personal()) }
        var message by remember { mutableStateOf("") }
        var busy by remember { mutableStateOf(false) }
        val scope=rememberCoroutineScope()
        val picker=rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()){uri->
            if(uri!=null) scope.launch {
                busy=true
                try {
                    personal=withContext(Dispatchers.IO){
                        require(uri.scheme=="content")
                        contentResolver.openInputStream(uri)!!.use { store.install(it) }
                    }
                    message="${personal.size}문항을 가져왔습니다."
                } catch(e:Exception){message="가져오지 못했습니다. 파일 형식과 저장 공간을 확인해 주세요."}
                finally {busy=false}
            }
        }
        if(message.isNotBlank())AlertDialog(onDismissRequest={message=""},text={Text(message)},
            confirmButton={TextButton(onClick={message=""}){Text("확인")}})
        val s=pending?:history.find { it.id==sid }
        val locked=pending!=null
        val screen=if(locked)"풀이" else if(page=="풀이" && s?.done==true)"결과" else page
        fun save(next:Session){
            val updated=next.expire(System.currentTimeMillis())
            if(!next.done || history.none{it.id==next.id && it.done}) {
                try {store.save(updated)}
                catch(e:android.database.SQLException){message="저장 실패 · 기기 저장 공간을 확인하세요."; return}
            }
            history=(listOf(updated)+history.filterNot { it.id==updated.id }).sortedByDescending{it.start}
            sid=updated.id
            page=if(updated.done) "결과" else "풀이"
        }
        fun start(rows:List<Item>, title:String="자체 · 예상 연습")=save(Session(title,rows))
        LaunchedEffect(pending?.id){
            if(pending!=null) while(true){
                now=System.currentTimeMillis()
                if(now>=pending.deadline){
                    dialog=""
                    save(history.first{it.id==pending.id}.finish(pending.deadline))
                    break
                }
                delay(250)
            }
        }
        if(pending!=null && dialog=="제출"){
            AlertDialog(onDismissRequest={dialog=""},title={Text("시험을 제출할까요?")},
                text={Text("미응답 ${pending.rows.size-pending.answers.size}문항 · 헷갈림 ${pending.flags.size}문항\n제출 후에는 답안을 변경할 수 없습니다.")},
                confirmButton={TextButton(onClick={dialog="";save(pending.finish())}){Text("제출하기")}},
                dismissButton={TextButton(onClick={dialog=""}){Text("계속 풀기")}})
        }
        if(pending!=null && dialog=="이동"){
            ExamNavigator(pending,close={dialog=""}){position->
                dialog=""
                save(pending.copy(index=position))
            }
        }
        val memory=remember{Json.decodeFromString<Pack>(assets.open("memory.json").bufferedReader().use{it.readText()}).items}
        val pool=personal.ifEmpty{bank}
        val label=if(personal.isEmpty()) "자체 · 예상" else "기출 · 복원"
        val unresolved=remember(history){history.filter{it.done}.sortedByDescending{it.end}.flatMap{row->
            row.rows.map{it to (row.answers[it.id]!=it.answer || it.id in row.flags)}
        }.distinctBy{it.first.id}.filter{it.second}.map{it.first}}
        val review=unresolved.filter{it.ids.size==4}
        BackHandler(page!="홈" || busy || locked){ if(locked) dialog="이동" else if(!busy) page="홈" }
        if(busy){ Column(Modifier.safeDrawingPadding().padding(24.dp)){
            Heading("개인 자료 검증 중")
            LinearProgressIndicator(Modifier.fillMaxWidth())
            Text("저장이 끝날 때까지 잠시 기다려 주세요.")
        };return }
        BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding(),contentAlignment=androidx.compose.ui.Alignment.TopCenter){
        val fontScale=androidx.compose.ui.platform.LocalDensity.current.fontScale
        val wide=maxWidth>=720.dp && maxHeight>=430.dp && maxWidth.value/fontScale>=600f
        val narrowContent=screen in listOf("기록","복습") ||
            (screen=="풀이" && s?.current?.kind=="암기 카드") ||
            (screen=="시험" && personal.isEmpty())
        val limit=if(wide && !narrowContent)1180.dp else 700.dp
        Column(Modifier.widthIn(max=limit).fillMaxSize().padding(horizontal=if(wide)28.dp else 20.dp)) {
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){
                if(pending!=null){
                    val sec=((pending.deadline-now+999)/1000).coerceIn(0,2400)
                    Text("%02d:%02d  ·  %d/40".format(sec/60,sec%60,pending.index+1),Modifier.padding(vertical=12.dp),fontWeight=FontWeight.Bold)
                    TextButton(onClick={dialog="이동"},modifier=Modifier.testTag("navigate")){Text("미응답 ${40-pending.answers.size} · 이동")}
                    TextButton(onClick={dialog="제출"}){Text("제출")}
                }else{
                TextButton(onClick={page="홈"}){Text("컴활 튜터  /  Mobile",fontWeight=FontWeight.Bold)}
                TextButton(onClick={page="기록"}){Text("기록")}
                }
            }
            key(screen,sid,s?.index) {
                Box(Modifier.weight(1f).fillMaxWidth()) {
                when(screen){
                    "홈" -> {
                        StudyLayout(wide,first={
                            val today=LocalDate.now().atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli()
                            Text("컴퓨터활용능력 2급 필기",color=MaterialTheme.colorScheme.primary,style=MaterialTheme.typography.labelLarge)
                            Heading("오늘 푼 문제 ${history.filter{it.rows.first().ids.size==4}.sumOf{it.times.values.count{t->t>=today}}}개")
                            fun studied(kind:String)=history.filter{it.rows.first().kind==kind}.sumOf{it.times.values.count{t->t>=today}}
                            val cards=studied("암기 카드")
                            val ox=studied("빠른 OX")
                            if(cards+ox>0) Text("암기 카드 ${cards}장 · OX ${ox}문제")
                            val unfinished=history.filterNot{it.done}
                            unfinished.maxByOrNull{it.times.values.maxOrNull()?:it.start}?.let{row->
                                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(6.dp)){
                                    Box(Modifier.weight(1f)){
                                        Action("${row.title} 이어하기   ${row.answers.size}/${row.rows.size}"){save(row)}
                                    }
                                    if(unfinished.size>1)TextButton(onClick={page="기록"},modifier=Modifier.heightIn(min=54.dp)){
                                        Text("기록 전체")
                                    }
                                }
                            }
                            val n=minOf(10,pool.distinctBy{it.group}.size)
                            Action("$label  ${n}문제 시작"){start(pool.shuffled().distinctBy{it.group}.take(n),label)}
                            if(wide){
                                history.filter{it.done && it.exam}.maxByOrNull{it.end}?.let{last->
                                    Text("최근 모의시험",fontWeight=FontWeight.Bold)
                                    Choice(last.title+"\n"+last.result){save(last)}
                                }
                            }
                        },second={
                            if(wide)Heading("학습 메뉴")
                            Choice("기출문제 풀이     회차 · 과목 선택"){page="기출"}
                            Choice("CBT 모의시험     40문항 · 40분"){page="시험"}
                            Choice("빠른 암기     카드 · OX"){page="암기"}
                            Choice("오답과 헷갈림     ${review.size}문항"){page="복습"}
                            HorizontalDivider()
                            Text("자체 제작 130 · 예상 14문항")
                            if(personal.isEmpty()) Text("기출을 풀려면 PC에서 만든 personal.cwt를 기기로 옮긴 후 아래에서 선택하세요.")
                            else Text("정기 기출 ${personal.count{it.kind=="정기 기출"}} · 비공식 복원 ${personal.count{it.kind=="복원"}}문항")
                            TextButton(onClick={picker.launch(arrayOf("*/*"))}){ Text("개인 기출 파일 가져오기") }

                        })
                    }
                    "암기" -> {
                            var type by rememberSaveable{mutableStateOf("암기 카드")}
                            var filter by rememberSaveable(type){mutableStateOf("전체")}
                            var unit by rememberSaveable(type,filter){mutableStateOf("")}
                            val items=memory.filter{it.kind==type}
                            fun matches(q:Item,category:String)=when(category){
                                "전체"->true
                                "엑셀 함수"->q.unit=="U15" && (q.kind=="빠른 OX" || q.stem.all{it in 'A'..'Z'})
                                "단축키"->listOf("Ctrl","Alt+","F11").any{it in q.stem+q.detail}
                                "혼동 개념"->q.unit in listOf("U03","U04","U13","U17")
                                else->category==q.subjectName
                            }
                            val categories=listOf("전체","엑셀 함수","단축키","혼동 개념","컴퓨터 일반","스프레드시트 일반")
                            val filtered=items.filter{matches(it,filter)}
                            val available=filtered.filter{unit=="" || it.unit==unit}
                            val count=minOf(5,available.size)
                            fun practiceLabel(n:Int)=if(type=="암기 카드") "카드 ${n}장 보기" else "OX ${n}문제 풀기"

                        StudyLayout(wide,first={
                            Heading("빠른 암기")
                            Text("카드와 OX는 모의시험 점수에 반영되지 않습니다.")
                            Tabs(listOf("암기 카드","빠른 OX"),type){type=it}
                            Tabs(categories.filter{c->items.any{matches(it,c)}},filter){filter=it}
                            Action(practiceLabel(count)){start(available.shuffled().take(count),type)}
                            if(available.size>=10) Choice(practiceLabel(10)){start(available.shuffled().take(10),type)}
                            val repeat=unresolved.filter{it.kind==type}
                            if(repeat.isNotEmpty()){
                                val batch=repeat.take(10)
                                val label=if(type=="암기 카드") "카드 ${batch.size}장 다시 보기" else "OX ${batch.size}문제 다시 풀기"
                                Choice(label){start(batch,"$type 복습")}
                            }
                        },second={
                            Heading("단원 선택")
                            Choice("모든 단원",unit==""){unit=""}
                            filtered.groupBy{it.unit}.toSortedMap().forEach{(key,list)->
                                Choice("${rules.units[key]}  ·  ${list.size}개",unit==key){unit=key}
                            }
                        })
                    }
                    "시험" -> {
                        StudyLayout(wide && personal.isNotEmpty(),first={
                            Heading("CBT 모의시험")
                            Text("40분 · 과목별 20문항\n과목마다 40점 이상, 평균 60점 이상이면 합격입니다. 앱을 닫아도 시간이 흐릅니다.")
                            Action("자체 · 예상 CBT 시작"){
                                save(rules.profile.exam("자체 · 예상",rules.profile.original(bank)))
                            }
                            Text("혼합 모의는 과목마다 정기 기출 4개, 비공식 복원 15개, 예상 1개로 구성합니다.")
                            val mixed=remember{runCatching{rules.mixed(bank+personal,history.flatMap{it.rows}.map{it.group}.toSet())}}
                            if(mixed.isSuccess) Action("혼합 모의 시작"){save(rules.profile.exam("혼합 모의",mixed.getOrThrow()))}
                            else Text(mixed.exceptionOrNull()?.message.orEmpty()+" · 홈에서 개인 자료를 가져오세요.")
                        },second={
                            if(personal.isNotEmpty()) Heading("회차별 시험")
                            Text("회차별 시험은 정답 주의 문항도 원문 정답표로 채점합니다.")
                            personal.groupBy{it.round}.forEach{(round,rows)->
                                val ordered=rows.sortedBy{it.number}
                                if(rows.size==40 && rows.distinctBy{it.group}.size==40)
                                    Choice("$round  ·  ${rows.first().kind}"){save(rules.profile.exam(round,ordered))}
                                else Text("$round · 중복 또는 문항 부족으로 연습만 가능")
                            }
                        })
                    }
                    "기출" -> {
                            var own by rememberSaveable { mutableStateOf(personal.isEmpty()) }
                            var sub by rememberSaveable { mutableStateOf("전체") }
                            val selected=(if(own)bank else personal).filter{sub=="전체" || it.subjectName==sub}

                        StudyLayout(wide && !own,first={
                            if(personal.isEmpty()) Text("홈에서 개인 기출을 가져올 수 있습니다. 지금은 자체 · 예상 문제만 이용 가능합니다.")
                            else Tabs(listOf("기출 · 복원","자체 · 예상"),if(own)"자체 · 예상" else "기출 · 복원"){own=it=="자체 · 예상"}
                            Heading("랜덤 풀이")
                            Tabs(listOf("전체","컴퓨터 일반","스프레드시트 일반"),sub){sub=it}
                            Row { listOf(5,10,20).forEach{ n->
                                TextButton(enabled=selected.distinctBy{it.group}.size>=n,onClick={start(selected.shuffled().distinctBy{it.group}.take(n),if(own)"자체 · 예상" else "기출 · 복원")}){Text("${n}문제")}
                            } }
                        },second={
                            if(!own) Heading("회차별 풀이")
                            selected.filter{it.round.isNotBlank()}.groupBy{it.round}.forEach{(name,rows)->
                                Choice("$name   ·   ${rows.first().kind} ${rows.size}문항"){start(rows.sortedBy{it.number},name)}
                            }
                        })
                    }

                    "기록" -> StudyLayout(false,first={
                            Heading("학습 기록")
                            if(history.isEmpty()) Text("아직 풀이 기록이 없습니다.")
                            history.forEach { row->
                                val date=Instant.ofEpochMilli(row.start).atZone(ZoneId.systemDefault()).toLocalDateTime()
                                Choice(date.format(java.time.format.DateTimeFormatter.ofPattern("MM.dd HH:mm"))+"    "+(if(row.exam)"CBT  " else "")+row.title+"\n"+row.result.ifEmpty{"이어하기"}){save(row)}
                            }
                    })
                    "복습" -> StudyLayout(false,first={
                            Heading("오답과 헷갈림")
                            if(review.isEmpty()) Text("완료한 풀이에서 복습할 문항이 없습니다.")
                            else Action("최근 ${minOf(10,review.size)}문제 다시 풀기"){start(review.take(10),"복습")}
                            review.forEach { q-> Choice(q.title+"  "+q.stem.take(45)){start(listOf(q),"복습")} }
                    })
                    "결과" -> if(s!=null) ResultPage(s,wide,
                        home={page="홈"},retry={start(s.review,"복습")},
                        again={save(s.profile!!.exam(s.title,s.rows))})
                    "풀이" -> if(s!=null) QuestionPage(s,rules,wide,::save)
                }
                }
                if(screen=="풀이" && s!=null){
                    if(s.current.kind=="암기 카드" && s.current.id in s.revealed){
                        Row(Modifier.fillMaxWidth().padding(vertical=6.dp),horizontalArrangement=Arrangement.spacedBy(10.dp)){
                            s.current.ids.forEach{value->
                                Box(Modifier.weight(1f)){
                                    Choice(value,s.answers[s.current.id]==value){save(s.choose(value))}
                                }
                            }
                        }
                    }
                    Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){
                        TextButton(enabled=s.index>0,onClick={save(s.copy(index=s.index-1))}){Text("이전")}
                        TextButton(onClick={
                            val id=s.current.id
                            save(s.copy(flags=if(id in s.flags)s.flags-id else s.flags+id))
                        }){Text(if(s.current.id in s.flags)"★ 헷갈림" else "☆ 헷갈림")}
                        val last=s.index==s.rows.lastIndex
                        Button(enabled=locked || s.current.id in s.answers,onClick={
                            if(last && locked) dialog="제출" else save(if(last)s.finish() else s.copy(index=s.index+1))
                        }){Text(if(last && locked)"제출" else if(last)"결과" else "다음")}
                    }
                }
            }
        }
        }
    }
}

@Composable fun Heading(text:String)=Text(text,style=MaterialTheme.typography.headlineSmall,fontWeight=FontWeight.Bold)
@Composable fun Action(text:String, click:()->Unit){
    Button(onClick=click,modifier=Modifier.fillMaxWidth().heightIn(min=54.dp)){Text(text)}
}
@Composable fun Choice(text:String,selected:Boolean=false,tag:String="",click:()->Unit){
    val colors=MaterialTheme.colorScheme
    Surface(onClick=click, shape=MaterialTheme.shapes.medium,
        color=if(selected)colors.secondaryContainer else colors.surface,
        border=BorderStroke(1.dp,if(selected)colors.primary else colors.outlineVariant),
        modifier=Modifier.fillMaxWidth().heightIn(min=52.dp).then(if(tag.isBlank())Modifier else Modifier.testTag(tag))){
        Text(text,Modifier.padding(15.dp),style=MaterialTheme.typography.bodyLarge)
    }
}
@Composable fun Explain(q:Item,a:String?){
    if(q.ids.size==2){
        if(q.kind=="빠른 OX")Heading(if(a==q.answer)"정답 · $a" else "내 답 $a · 정답 ${q.answer}")
        Text(q.detail)
        return
    }
    val i=q.ids.indexOf(q.answer)
    Text((if(a==q.answer)"맞았습니다" else if(a==null)"미응답" else "내 답 ${q.ids.indexOf(a)+1}번")+
        "   ·   정답 ${i+1}번  ${q.options[i]}",Modifier.testTag("feedback"),fontWeight=FontWeight.Bold,color=MaterialTheme.colorScheme.primary)
    if(a!=q.answer && a!=null) q.feedback.getOrNull(q.ids.indexOf(a))?.let{Text(it)}
    Text(q.feedback.getOrNull(i)?:q.comment.ifBlank{"등록된 해설이 없습니다."})
    if(q.feedback.isNotEmpty() && q.comment.isNotBlank()) Text(q.comment)
    Pictures(q.media.last())
}

@Composable fun Prompt(q:Item,wide:Boolean){
    Text(q.title+(if(q.round.isEmpty())"" else " · "+q.kind)+"  ·  "+q.compat,style=MaterialTheme.typography.labelLarge)
    if(q.caution.isNotBlank()) Text(q.caution,style=MaterialTheme.typography.bodySmall)
    if(q.kind!="복원") Text(q.stem,style=if(wide)MaterialTheme.typography.titleLarge else MaterialTheme.typography.titleMedium)
    Pictures(q.media.first())
}

@Composable fun Options(q:Item,a:String?,choose:(String)->Unit){
    q.ids.forEachIndexed { i,id->
        Choice(if(q.kind=="복원") "${i+1}번" else "${i+1}   ${q.options[i]}",a==id,"option-$i"){choose(id)}
        Pictures(q.media[i+1])
    }
}

@Composable fun Pictures(keys:List<String>){
    val ctx=LocalContext.current
    keys.forEach { hash->
        val image=remember(hash){
            Store(ctx).use { db->db.image(hash)?.let{ BitmapFactory.decodeByteArray(it,0,it.size)?.asImageBitmap() } }
        }
        if(image==null) Text("원문을 불러올 수 없습니다. 개인 자료를 다시 가져오세요.")
        else {
            var zoom by rememberSaveable(hash){mutableIntStateOf(1)}
            BoxWithConstraints(Modifier.fillMaxWidth()) {
                val width=maxWidth*zoom
                Box(Modifier.horizontalScroll(rememberScrollState())){
                    Image(image,"원문 자료",Modifier.width(width).aspectRatio(image.width.toFloat()/image.height))
                }
            }
            TextButton(onClick={zoom=zoom%3+1}){Text("원문 ${zoom}배  ·  배율 변경")}
        }
    }
}

@Composable fun Tabs(values:List<String>,current:String,select:(String)->Unit){
    Row(Modifier.horizontalScroll(rememberScrollState()),horizontalArrangement=Arrangement.spacedBy(6.dp)){
        values.forEach { value->FilterChip(current==value,{select(value)},{Text(value)},modifier=Modifier.testTag("filter-$value")) }
    }
}
