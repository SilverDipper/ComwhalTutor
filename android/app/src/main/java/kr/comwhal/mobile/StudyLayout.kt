package kr.comwhal.mobile

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/** A compact window scrolls as a single page. Each side of a wide window scrolls independently. */
@Composable
fun StudyLayout(
    wide:Boolean,
    leftWeight:Float=0.48f,
    rightKey:Any?=null,
    first:@Composable ColumnScope.()->Unit,
    second:@Composable ColumnScope.()->Unit={}
) {
    val gap=Arrangement.spacedBy(14.dp)
    if(!wide){
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(vertical=12.dp),
            verticalArrangement=gap) {
            first()
            second()
        }
        return
    }
    Row(Modifier.fillMaxSize().padding(vertical=12.dp).testTag("split"),
        horizontalArrangement=Arrangement.spacedBy(22.dp)){
        Column(Modifier.weight(leftWeight).testTag("left").verticalScroll(rememberScrollState()).padding(bottom=16.dp),
            verticalArrangement=gap,content=first)
        VerticalDivider()
        val rightScroll=key(rightKey){rememberScrollState()}
        Column(Modifier.weight(1f-leftWeight).testTag("right").verticalScroll(rightScroll).padding(bottom=16.dp),
            verticalArrangement=gap,content=second)
    }
}

@Composable
fun QuestionPage(s:Session,rules:Rules,wide:Boolean,save:(Session)->Unit) {
    val q=s.current
    val answer=s.answers[q.id]
    val card=q.kind=="암기 카드"
    val split=wide && !card
    StudyLayout(split,if(q.kind=="복원")0.58f else 0.50f,first={
        LinearProgressIndicator(progress={(s.index+1f)/s.rows.size},modifier=Modifier.fillMaxWidth())
        Text((if(s.exam)"" else "${s.index+1} / ${s.rows.size}  ·  ")+q.subjectName,
            color=MaterialTheme.colorScheme.primary,fontWeight=FontWeight.Bold)
        Text(rules.units[q.unit].orEmpty(), style=MaterialTheme.typography.titleMedium)
        when(q.kind){
            "암기 카드" -> {
                Text("암기 카드 · "+q.compat.substringAfter(" · "),style=MaterialTheme.typography.labelMedium)
                val flipped=q.id in s.revealed
                Surface(onClick={save(s.flip())},color=MaterialTheme.colorScheme.secondaryContainer,
                    shape=MaterialTheme.shapes.large,modifier=Modifier.fillMaxWidth().heightIn(min=if(wide)320.dp else 230.dp)){
                    Column(Modifier.padding(24.dp),verticalArrangement=Arrangement.Center){
                        Heading(q.stem)
                        Spacer(Modifier.height(22.dp))
                        Text(if(flipped)q.detail else "카드를 누르면 뜻이 나옵니다.",style=MaterialTheme.typography.bodyLarge)
                    }
                }
            }
            "빠른 OX" -> {
                Text("빠른 OX · "+q.compat.substringAfter(" · "),style=MaterialTheme.typography.labelMedium)
                Heading(q.stem)
            }
            else -> Prompt(q,split)
        }
    },second={
        if(!card){
            if(split) Text("답 선택",style=MaterialTheme.typography.titleMedium,fontWeight=FontWeight.Bold)
            if(q.kind=="빠른 OX") {
                q.ids.forEach{value->Choice(value,answer==value){save(s.choose(value))}}
            } else Options(q,answer){save(s.choose(it))}
            if(!s.exam && answer!=null) {
                HorizontalDivider()
                Explain(q,answer)
            }
        }
    })
}

@Composable
fun ResultPage(s:Session,wide:Boolean,home:()->Unit,retry:()->Unit,again:()->Unit) {
    var selected by rememberSaveable(s.id){mutableIntStateOf(-1)}
    var filter by rememberSaveable(s.id){mutableStateOf("전체")}
    val cards=s.rows.first().kind=="암기 카드"
    val incorrect=if(cards)"몰랐어요" else "오답"
    val filters=listOf("전체",incorrect,"헷갈림")+if(s.exam)listOf("미응답") else emptyList()
    val indices=s.rows.indices.filter { i->
        val q=s.rows[i]
        when(filter){
            incorrect->q.id in s.answers && s.answers[q.id]!=q.answer
            "헷갈림"->q.id in s.flags
            "미응답"->q.id !in s.answers
            else->true
        }
    }
    val active=if(selected in indices)selected else if(wide)indices.firstOrNull() else null
    StudyLayout(wide,0.41f,rightKey=active,first={
        Text(s.title)
        Heading(s.result)
        if(s.exam && s.end==s.deadline)Text("시간 만료로 자동 제출했습니다.")
        if(s.exam)Choice("같은 시험 다시 풀기",click=again)
        Action("홈으로",home)
        if(s.review.isNotEmpty()) Choice("다시 볼 항목 풀기 · ${s.review.size}개",click=retry)
        Tabs(filters,filter){filter=it;selected=-1}
        if(indices.isEmpty())Text("해당하는 문항이 없습니다.")
        indices.forEach { i->
            val q=s.rows[i]
            val a=s.answers[q.id]
            val status=if(cards)a else if(a==null)"미응답" else if(a==q.answer)"정답" else "오답"
            Choice("${i+1}. $status"+(if(q.id in s.flags)" ★ " else "  ")+q.stem.take(40),
                active==i,"review-$i"){selected=if(!wide && selected==i)-1 else i}
            if(!wide && i==active) ReviewItem(q,a)
        }
    },second={
        if(wide && active!=null) {
            key(active){
                Text("${active+1}번 해설",style=MaterialTheme.typography.titleLarge)
                val q=s.rows[active]
                ReviewItem(q,s.answers[q.id])
            }
        }
    })
}

@Composable private fun ReviewItem(q:Item,answer:String?){
    if(q.ids.size==2) Text(q.stem) else {
        Prompt(q,false)
        Options(q,answer){}
    }
    Explain(q,answer)
}

@Composable
fun ExamNavigator(s:Session,close:()->Unit,jump:(Int)->Unit) {
    var filter by rememberSaveable{mutableStateOf("전체")}
    androidx.compose.ui.window.Dialog(onDismissRequest=close,
        properties=androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth=false)){
        Surface(Modifier.safeDrawingPadding().padding(12.dp).widthIn(max=820.dp).fillMaxWidth(),
            shape=MaterialTheme.shapes.large){
            Column(Modifier.padding(16.dp),verticalArrangement=Arrangement.spacedBy(8.dp)){
                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween){
                    Heading("문항 이동")
                    TextButton(onClick=close){Text("닫기")}
                }
                Tabs(listOf("전체","미응답","헷갈림"),filter){filter=it}
                BoxWithConstraints(Modifier.weight(1f,fill=false).fillMaxWidth()){
                    val columns=if(maxWidth>=660.dp) 10 else if(maxWidth>=268.dp) 5 else 4
                    val visible=s.rows.indices.filter{ i->
                        when(filter){
                            "미응답" -> s.rows[i].id !in s.answers
                            "헷갈림" -> s.rows[i].id in s.flags
                            else -> true
                        }
                    }
                    Column(Modifier.verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(5.dp)){
                        if(visible.isEmpty())Text("해당하는 문항이 없습니다.")
                        visible.groupBy{s.rows[it].subjectName}.forEach{(name,indices)->
                            Text(name,Modifier.padding(top=6.dp),fontWeight=FontWeight.Bold)
                            indices.chunked(columns).forEach{line->
                                Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.spacedBy(4.dp)){
                                    repeat(columns){col->
                                        val i=line.getOrNull(col)
                                        if(i==null) Spacer(Modifier.weight(1f))
                                        else {
                                            val id=s.rows[i].id
                                            val colors=MaterialTheme.colorScheme
                                            val bg=when{
                                                i==s.index->colors.primary
                                                id in s.answers->colors.secondaryContainer
                                                else->colors.surface
                                            }
                                            Surface(onClick={jump(i)},color=bg,shape=MaterialTheme.shapes.small,
                                                border=androidx.compose.foundation.BorderStroke(1.dp,colors.outlineVariant),
                                                modifier=Modifier.weight(1f).heightIn(min=52.dp).testTag("jump-$i")){
                                                Column(horizontalAlignment=androidx.compose.ui.Alignment.CenterHorizontally,
                                                    verticalArrangement=Arrangement.Center){
                                                    Text("${i+1}"+if(id in s.flags)" ★" else "",fontWeight=FontWeight.Bold)
                                                    Text(s.answers[id]?.let{"${it}번"}?:"미응답",style=MaterialTheme.typography.labelSmall)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
