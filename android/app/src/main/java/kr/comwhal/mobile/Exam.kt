package kr.comwhal.mobile

import kotlinx.serialization.Serializable

@Serializable data class Rules(val profile:Profile,val mix:Map<String,Int>,val units:Map<String,String>)
@Serializable data class Profile(
    val subjects:List<String>,val seconds:Int,val min_subject:Int,val min_average:Int,
    val planned_split:List<Int>,val revision:String,val total:Int,val scope_2027:String
)
data class Score(val scores:List<Int>,val average:Double,val passed:Boolean,val missing:Int){
    override fun toString()="컴퓨터 일반 ${scores[0]}점\n스프레드시트 일반 ${scores[1]}점\n평균 ${average}점 · ${if(passed)"합격" else "불합격"} · 미응답 ${missing}개"
}

fun Profile.grade(rows:List<Item>,answers:Map<String,String>):Score{
    require(rows.size==total && rows.distinctBy{it.id}.size==total)
    require(answers.keys.all{key->rows.any{it.id==key && answers[key] in it.ids}})
    val scores=subjects.mapIndexed { i,sub->
        val part=rows.filter{it.subject==sub}
        require(part.size==planned_split[i])
        100*part.count{answers[it.id]==it.answer}/part.size
    }
    return Score(scores,scores.average(),scores.min()>=min_subject && scores.average()>=min_average,total-answers.size)
}

fun Rules.mixed(pool:List<Item>,seen:Set<String> = emptySet()):List<Item>{
    val used=mutableSetOf<String>()
    return profile.subjects.flatMap{sub->
        mix.flatMap{(kind,n)->
            val selected=pool.filter{it.subject==sub && it.eligible && it.kind==kind}
                .shuffled().sortedBy{it.group in seen}.asSequence().filter{used.add(it.group)}.take(n).toList()
            require(selected.size==n){
                (if(sub=="computer")"컴퓨터 일반" else "스프레드시트 일반")+" $kind ${n-selected.size}문항 부족"
            }
            selected
        }.shuffled()
    }
}

fun Profile.original(bank:List<Item>):List<Item> = subjects.flatMapIndexed{i,sub->
    bank.filter{it.subject==sub && it.kind in listOf("자체 제작","예상") && it.eligible}
        .shuffled().distinctBy{it.group}.take(planned_split[i])
}

fun Profile.exam(title:String,rows:List<Item>,now:Long=System.currentTimeMillis()):Session {
    require(rows.distinctBy{it.group}.size==total){"중복 유형 또는 문항 부족으로 시험을 시작할 수 없습니다."}
    require(rows.map{it.subject}==subjects.flatMapIndexed{i,s->List(planned_split[i]){s}}){"과목 배정 오류"}
    grade(rows,emptyMap())
    return Session(title,rows,start=now,deadline=now+seconds*1000L,profile=this)
}
