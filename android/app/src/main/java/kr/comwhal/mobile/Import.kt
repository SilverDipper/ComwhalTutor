package kr.comwhal.mobile

import android.graphics.BitmapFactory
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.*
import java.security.MessageDigest

private fun DataInputStream.block(limit:Int, key:String?=null):ByteArray {
    val size=readInt()
    require(size in 1..limit)
    val expected=ByteArray(32).also{ readFully(it) }
    val bytes=ByteArray(size).also{ readFully(it) }
    val hash=MessageDigest.getInstance("SHA-256").digest(bytes)
    require(hash.contentEquals(expected))
    if(key!=null) require(hash.joinToString(""){"%02x".format(it)}==key)
    return bytes
}

fun Pack.validatePersonal(){
    require(schema==1 && version=="1.0-1" && items.size in 1..4000)
    require(items.distinctBy{it.id}.size==items.size)
    val digest=Regex("[0-9a-f]{64}")
    items.forEach { q->
        require(q.round.isNotBlank() && q.number in 1..40 && q.id==q.round+"-"+q.number.toString().padStart(2,'0'))
        require(q.group.isNotBlank() && digest.matches(q.version) && q.stem.isNotBlank())
        val unit=q.unit.removePrefix("U").toInt()
        require(unit in 1..22 && q.unit=="U"+unit.toString().padStart(2,'0'))
        require(q.subject==if(unit<=8)"computer" else "spreadsheet")
        require((q.number<=20)==(unit<=8))
        require(q.kind in listOf("정기 기출","복원") && q.compat.isNotBlank())
        require(q.eligible==(!q.disputed && q.compat in listOf("버전 주의","개념 복습")))
        require(q.ids==listOf("1","2","3","4") && q.answer in q.ids && q.options.size==4)
        require(q.feedback.isEmpty() || q.feedback.size==4)
        require(q.media.size==6 && q.media.flatten().all{digest.matches(it)})
        if(q.kind=="복원") require(q.media.first().isNotEmpty())
        else {
            require(q.options.indices.all{q.options[it].isNotBlank() || q.media[it+1].isNotEmpty()})
            require(q.options.indices.map{q.options[it].trim() to q.media[it+1]}.distinct().size==4)
        }
    }
}

fun Store.install(input:InputStream):List<Item> {
    val stream=DataInputStream(input.buffered())
    require(stream.readInt()==0x43575431)
    val payload=stream.block(16_000_000).decodeToString(throwOnInvalidSequence=true)
    val pack=Json.decodeFromString<Pack>(payload)
    pack.validatePersonal()
    val keys=pack.items.flatMap{it.media.flatten()}.toSortedSet()
    val db=writableDatabase
    db.beginTransaction()
    try {
        var size=0L
        for(key in keys) {
            val data=stream.block(1_500_000,key)
            size+=data.size
            require(size<=350_000_000)
            val bounds=BitmapFactory.Options().apply{inJustDecodeBounds=true}
            BitmapFactory.decodeByteArray(data,0,data.size,bounds)
            require(bounds.outMimeType=="image/png" && bounds.outWidth>0 && bounds.outHeight>0 &&
                bounds.outWidth.toLong()*bounds.outHeight<=8_000_000)
            requireNotNull(BitmapFactory.decodeByteArray(data,0,data.size)).recycle()
            db.execSQL("INSERT OR IGNORE INTO images VALUES(?,?)",arrayOf(key,data))
        }
        require(stream.read()==-1)
        db.delete("personal",null,null)
        pack.items.forEach { db.execSQL("INSERT INTO personal VALUES(?,?)",arrayOf(it.id,Json.encodeToString(it))) }
        db.setTransactionSuccessful()
    } finally { db.endTransaction() }
    return pack.items
}
