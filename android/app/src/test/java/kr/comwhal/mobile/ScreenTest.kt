package kr.comwhal.mobile

import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import org.junit.*
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.*

@RunWith(RobolectricTestRunner::class)
@Config(sdk=[34],qualifiers="ko-rKR-w360dp-h740dp-xhdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class ScreenTest {
    @get:Rule val ui=createAndroidComposeRule<MainActivity>()
    fun click(part:String)=ui.onAllNodesWithText(part,substring=true).onFirst().performScrollTo().performClick()
    fun screenshot(name:String){
        ui.waitForIdle()
        ui.runOnIdle{
            val view=ui.activity.window.decorView
            val bmp=android.graphics.Bitmap.createBitmap(view.width,view.height,android.graphics.Bitmap.Config.ARGB_8888)
            view.draw(android.graphics.Canvas(bmp))
            val dir=java.io.File("../build/previews").apply{mkdirs()}
            dir.resolve("$name.png").outputStream().use{bmp.compress(android.graphics.Bitmap.CompressFormat.PNG,100,it)}
        }
    }
    @Config(qualifiers="ko-rKR-w320dp-h640dp-night-hdpi")
    @Test fun exam(){
        screenshot("dark")
        click("CBT 모의시험")
        click("예상 CBT 시작")
        screenshot("exam")
        ui.onNodeWithTag("option-0").performScrollTo().performClick()
        ui.onNodeWithTag("feedback").assertDoesNotExist()
        ui.onNodeWithText("☆ 헷갈림").performClick()
        ui.onNodeWithText("다음").performClick()
        ui.onNodeWithText("이전").performClick()
        ui.activityRule.scenario.recreate()
        ui.onNodeWithText("★ 헷갈림").assertExists()
        ui.onNodeWithTag("navigate").performClick()
        ui.onNodeWithText("헷갈림").performClick()
        ui.onNodeWithTag("jump-0").assertIsDisplayed().performClick()
        ui.onNodeWithText("제출").performClick()
        ui.onNodeWithText("제출하기").performClick()
        ui.onNodeWithText("미응답 39개",substring=true).assertExists()
    }
    @Test fun imported(){
        val file=java.io.File("../private/personal.cwt")
        Assume.assumeTrue(file.exists())
        val store=ui.activity.store
        val items=file.inputStream().use{store.install(it)}
        val q=items.first{it.kind=="복원" && it.subject=="spreadsheet" && it.media[5].isNotEmpty()}
        store.save(Session("PDF",listOf(q)))
        ui.activityRule.scenario.recreate()
        click("PDF 이어하기")
        click("원문 1배")
        ui.onNodeWithText("원문 2배",substring=true).assertExists()
        ui.onNodeWithTag("option-0").performScrollTo().performClick()
        ui.onNodeWithTag("feedback").assertExists()
        ui.onAllNodesWithContentDescription("원문 자료").assertCountEquals(q.media.flatten().size)
        ui.onNodeWithText("결과").performClick()
        click("홈으로")
        click("CBT 모의시험")
        click("혼합 모의 시작")
        ui.onNodeWithText("제출").assertExists()
    }
    @Test fun journey(){
        screenshot("home")
        click("10문제 시작")
        repeat(10){
            ui.onNodeWithTag("option-0").performScrollTo().performClick()
            ui.onNodeWithTag("feedback").assertExists()
            ui.onNodeWithText(if(it==9)"결과" else "다음").performClick()
        }
        ui.onNodeWithText("기록").performClick()
        click("10문항 중")
        click("홈으로")
        click("빠른 암기")
        click("카드 5장 보기")
        ui.onNodeWithText("알았어요").assertDoesNotExist()
        click("카드를 누르면")
        screenshot("card")
        ui.onNodeWithText("몰랐어요").assertIsDisplayed().performClick()
        ui.onNodeWithText("다음").assertIsEnabled()
    }
    @Test fun repeatCards(){
        click("빠른 암기")
        click("카드 5장 보기")
        repeat(5){
            click("카드를 누르면")
            ui.onNodeWithText(if(it==0)"몰랐어요" else "알았어요").assertIsDisplayed().performClick()
            ui.onNodeWithText(if(it==4)"결과" else "다음").performClick()
        }
        ui.onNodeWithText("아는 카드 4장 · 모르는 카드 1장").assertExists()
        click("홈으로")
        click("빠른 암기")
        click("카드 1장 다시 보기")
        ui.onNodeWithText("카드를 누르면 뜻이 나옵니다.").assertExists()
    }
    @Test fun ox(){
        click("빠른 암기")
        click("빠른 OX")
        click("OX 5문제 풀기")
        repeat(5){
            ui.onNodeWithText("O").performScrollTo().performClick()
            ui.onNodeWithText("다음").apply { if(it<4)assertIsEnabled() }
            ui.onNodeWithText(if(it==4)"결과" else "다음").performClick()
        }
        ui.onNodeWithText("OX 정답률",substring=true).assertExists()
        click("홈으로")
        ui.onNodeWithText("암기 카드 0장 · OX 5문제").assertExists()
        ui.onNodeWithText("오늘 푼 문제 0개").assertExists()
    }

    @Config(qualifiers="ko-rKR-w1280dp-h800dp-land-mdpi")
    @Test fun tabletExam(){
        ui.onNodeWithTag("split").assertIsDisplayed()
        screenshot("wideHome")
        click("CBT 모의시험")
        click("예상 CBT 시작")
        ui.onNodeWithTag("left").assertIsDisplayed()
        ui.onNodeWithTag("right").assertIsDisplayed()
        ui.onNodeWithTag("option-0").performClick()
        ui.onNodeWithTag("feedback").assertDoesNotExist()
        screenshot("wideExam")
        ui.onNodeWithTag("navigate").performClick()
        ui.onNodeWithTag("jump-39").assertIsDisplayed()
        ui.onNodeWithTag("filter-미응답").performClick()
        ui.onNodeWithTag("jump-0").assertDoesNotExist()
        ui.onNodeWithTag("jump-39").performClick()
        ui.onNodeWithText("40/40",substring=true).assertExists()
        ui.onNodeWithTag("navigate").performClick()
        ui.onNodeWithTag("jump-0").performClick()
        ui.onNodeWithText("제출").performClick()
        ui.onNodeWithText("제출하기").performClick()
        ui.onNodeWithText("미응답").performClick()
        ui.onNodeWithTag("review-0").assertDoesNotExist()
        ui.onNodeWithTag("review-1").assertExists()
        ui.onNodeWithText("2번 해설").assertExists()
        screenshot("wideResult")
    }
    @Config(qualifiers="ko-rKR-w800dp-h1280dp-night-mdpi")
    @Test fun tabletPortrait(){
        click("빠른 암기")
        ui.onNodeWithText("단원 선택").assertIsDisplayed()
        screenshot("portraitMemory")
        click("카드 5장 보기")
        ui.onNodeWithTag("split").assertDoesNotExist()
        click("카드를 누르면")
        ui.onNodeWithText("알았어요").assertIsDisplayed()
    }
    @Config(qualifiers="ko-rKR-w600dp-h960dp-mdpi")
    @Test fun compactTablet(){
        ui.onNodeWithTag("split").assertDoesNotExist()
        click("10문제 시작")
        ui.onNodeWithTag("option-0").performScrollTo().performClick()
        ui.onNodeWithTag("feedback").assertExists()
        screenshot("compactTablet")
    }
}
