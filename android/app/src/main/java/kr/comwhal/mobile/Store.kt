package kr.comwhal.mobile

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

class Store(context:Context):SQLiteOpenHelper(context,"mobile.db",null,2) {
    override fun onCreate(db:SQLiteDatabase) {
        db.execSQL("CREATE TABLE sessions(id TEXT PRIMARY KEY, started INTEGER, ended INTEGER, snapshot TEXT)")
        contentTables(db)
    }
    private fun contentTables(db:SQLiteDatabase){
        db.execSQL("CREATE TABLE images(hash TEXT PRIMARY KEY, bytes BLOB NOT NULL)")
        db.execSQL("CREATE TABLE personal(id TEXT PRIMARY KEY, item TEXT NOT NULL)")
    }
    fun personal()=readableDatabase.rawQuery("SELECT item FROM personal ORDER BY rowid",null).use {
        buildList { while(it.moveToNext()) add(Json.decodeFromString<Item>(it.getString(0))) }
    }
    fun image(key:String)=readableDatabase.rawQuery("SELECT bytes FROM images WHERE hash=?",arrayOf(key)).use {
        if(it.moveToFirst()) it.getBlob(0) else null
    }
    override fun onUpgrade(db:SQLiteDatabase, old:Int, new:Int) {
        if(old==1 && new==2) return contentTables(db)
        error("지원하지 않는 기록 버전입니다. 기존 기록을 유지합니다.")
    }
    fun save(s:Session) {
        val snapshot=Json { encodeDefaults=true }.encodeToString(s)
        val db=writableDatabase
        db.beginTransaction()
        try {
            db.execSQL("INSERT OR IGNORE INTO sessions VALUES(?,?,?,?)",arrayOf(s.id,s.start,s.end,snapshot))
            db.execSQL("UPDATE sessions SET ended=?,snapshot=? WHERE id=? AND ended=0",arrayOf(s.end,snapshot,s.id))
            db.setTransactionSuccessful()
        } finally { db.endTransaction() }
    }
    fun all() = readableDatabase.rawQuery("SELECT snapshot,started FROM sessions ORDER BY started DESC",null).use {
        buildList { while(it.moveToNext()) add(Json.decodeFromString<Session>(it.getString(0)).copy(start=it.getLong(1))) }
    }
}
