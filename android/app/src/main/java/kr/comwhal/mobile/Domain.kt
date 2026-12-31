package kr.comwhal.mobile

import kotlinx.serialization.Serializable
import java.util.UUID

@Serializable
data class Pack(val schema:Int, val version:String, val items:List<Item>)

@Serializable
data class Item(
    val id:String, val group:String, val version:String, val kind:String,
    val unit:String, val subject:String, val stem:String, val ids:List<String>,
    val options:List<String>, val answer:String, val feedback:List<String>,
    val compat:String, val eligible:Boolean, val detail:String="",
    val round:String="", val number:Int=0, val disputed:Boolean=false,
    val caution:String="", val comment:String="",
    val media:List<List<String>> = List(6){emptyList()}
) {
    val title get() = if(round.isEmpty()) kind else "$round · ${number}번"
    val subjectName get() = if(subject=="computer") "컴퓨터 일반" else "스프레드시트 일반"
}

@Serializable
data class Session(
    val title:String, val rows:List<Item>,
    val id:String=UUID.randomUUID().toString(), val start:Long=System.currentTimeMillis(),
    val index:Int=0, val answers:Map<String,String> = emptyMap(),
    val times:Map<String,Long> = emptyMap(), val flags:Set<String> = emptySet(),
    val flipped:Set<String> = emptySet(),
    val profile:Profile?=null, val end:Long=0, val deadline:Long=0, val result:String=""
) {
    val revealed:Set<String> get() = flipped
    fun flip()=if(done || current.kind!="암기 카드") this else copy(flipped=flipped+current.id)
    val exam get() = profile!=null
    fun expire(now:Long)=if(exam && !done && now>=deadline) finish(deadline) else this
    val done get() = end!=0L
    val current get() = rows[index]
    val correct get() = rows.count { answers[it.id]==it.answer }
    val review get() = rows.filter { answers[it.id]!=it.answer || it.id in flags }
    fun choose(value:String, now:Long=System.currentTimeMillis()):Session {
        val q=current
        require(value in q.ids)
        if(q.kind=="암기 카드" && q.id !in revealed) return this
        if(done || (!exam && q.id in answers)) return this
        if(exam && now>=deadline) return finish(deadline)
        return copy(answers=answers+(q.id to value), times=times+(q.id to now))
    }
    fun finish(now:Long=System.currentTimeMillis()):Session {
        if(done) return this
        if(profile!=null) return copy(end=minOf(now,deadline),result=profile.grade(rows,answers).toString())
        require(answers.size==rows.size)
        if(rows.all{it.kind=="암기 카드"})return copy(end=now,result="아는 카드 ${correct}장 · 모르는 카드 ${rows.size-correct}장")
        if(rows.all{it.kind=="빠른 OX"})return copy(end=now,result="OX 정답률 ${100*correct/rows.size}%  ($correct/${rows.size})")
        return copy(end=now,result="${rows.size}문항 중 ${correct}개 정답")
    }
}
