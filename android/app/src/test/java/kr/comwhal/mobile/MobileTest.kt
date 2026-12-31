package kr.comwhal.mobile

import org.junit.Test
import org.junit.Assert.*
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import kotlinx.serialization.json.Json

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[34])
class MobileTest {
    val ctx get()=RuntimeEnvironment.getApplication()
    fun asset(name:String)=ctx.assets.open(name).bufferedReader().use{it.readText()}
    val base by lazy { Json.decodeFromString<Pack>(asset("base.json")).items }
    @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
    @Test fun personal(){
        val file=java.io.File("../private/personal.cwt")
        org.junit.Assume.assumeTrue(file.exists())
        Store(ctx).use { db->
            val list=file.inputStream().use{db.install(it)}
            assertEquals(1320,list.size)
            assertEquals(1187,list.count{it.eligible})
            repeat(10){
                val mixed=rules.mixed(base+list)
                rules.profile.exam("혼합",mixed)
                mixed.groupBy{it.subject}.values.forEach{assertEquals(rules.mix,it.groupingBy{it.kind}.eachCount())}
            }
            assertEquals(list,db.personal())
            val good=Pack(1,"1.0-1",list.take(1))
            val one=list.first()
            listOf(good.copy(schema=2),good.copy(items=listOf(one,one)),
                good.copy(items=listOf(one.copy(answer="7"))),
                good.copy(items=listOf(one.copy(media=List(6){emptyList()})))
            ).forEach{assertTrue(runCatching{it.validatePersonal()}.isFailure)}
            assertTrue(runCatching{file.inputStream().use{
                db.install(it.readNBytes(10000000).inputStream())
            }}.isFailure)
            assertEquals(list,db.personal())
            val broken=file.inputStream().use{it.readNBytes(3_000_000)}
            broken[50]=(broken[50].toInt() xor 1).toByte()
            assertTrue(runCatching{db.install(broken.inputStream())}.isFailure)
            assertEquals(list,db.personal())
        }
    }
    val rules by lazy{Json.decodeFromString<Rules>(asset("rules.json"))}
    val sheet by lazy{rules.profile.subjects.flatMap{sub->base.filter{it.subject==sub}.take(20)}}
    @Test fun pcParity(){
        val cases=Json.decodeFromString<List<List<Double>>>(javaClass.getResource("/pc.json")!!.readText())
        assertEquals(441,cases.size)
        for(c in cases){
            val answers=(sheet.take(c[0].toInt())+sheet.drop(20).take(c[1].toInt())).associate{it.id to it.answer}
            val result=rules.profile.grade(sheet,answers)
            assertEquals(Score(listOf(c[2].toInt(),c[3].toInt()),c[4],c[5]==1.0,c[6].toInt()),result)
        }
    }
    @Test fun timed(){
        assertTrue(runCatching{rules.mixed(base)}.isFailure)
        assertTrue(runCatching{rules.profile.exam("중복",sheet.dropLast(1)+sheet.first())}.isFailure)
        assertTrue(runCatching{rules.profile.exam("오류",sheet.reversed())}.isFailure)
        val attempt=rules.profile.exam("CBT",sheet,100)
        val s=attempt.copy(flags=setOf(sheet.first().id)).choose("1",120).choose("2",130)
        Store(ctx).use{it.save(s)}
        Store(ctx).use{
            val row=it.all().single()
            assertEquals(s,row.expire(2400099))
            val finished=row.choose("3",2400100)
            assertEquals("2",finished.answers.values.single())
            assertTrue(finished.done)
            assertEquals(finished,finished.finish())
            it.save(finished)
            it.save(attempt.finish(110))
            assertEquals(finished,it.all().single())
        }
    }
    @Test fun migration(){
        val db=ctx.openOrCreateDatabase("mobile.db",0,null)
        db.execSQL("CREATE TABLE sessions(id TEXT PRIMARY KEY, started INTEGER, ended INTEGER, snapshot TEXT)")
        val s=Session("이전",sheet)
        db.execSQL("INSERT INTO sessions VALUES(?,?,?,?)",arrayOf(s.id,s.start,s.end,Json.encodeToString(Session.serializer(),s)))
        db.version=1
        db.close()
        Store(ctx).use{
            assertEquals(s,it.all().single())
            assertTrue(it.personal().isEmpty())
        }
    }
    @Test fun memory(){
        val items=Json.decodeFromString<Pack>(asset("memory.json")).items
        assertEquals(205,items.size)
        val card=items.first()
        val session=Session("카드",listOf(card))
        assertEquals(session,session.choose("알았어요"))
        val wrong=session.flip().choose("몰랐어요").choose("알았어요").finish()
        assertEquals(listOf(card),wrong.review)
        assertFalse(wrong.exam)
        val ox=items.last()
        val result=Session("OX",listOf(ox)).choose(ox.answer).finish()
        assertTrue(result.result.contains("100%"))
        assertFalse(result.exam)
        Store(ctx).use{it.save(wrong);it.save(result)}
        Store(ctx).use{assertEquals(setOf(wrong,result),it.all().toSet())}
    }
    @Test fun practice(){
        assertEquals(144,base.size)
        var s=Session("연습",base.take(10))
        val db=Store(ctx)
        s.rows.forEachIndexed { i,q->
            s=s.copy(index=i,flags=setOf(q.id)).choose(q.answer)
            db.save(s)
        }
        db.close()
        Store(ctx).use {
            assertEquals(s,it.all().single())
            it.save(s.finish())
            it.save(s.copy(answers=emptyMap()))
            assertEquals(10,it.all().single().correct)
            assertTrue(it.all().single().done)
        }
    }
}
