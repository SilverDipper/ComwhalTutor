# Run in PowerShell 7 with desktop Excel. Only a new unsaved workbook is used.
$ErrorActionPreference='Stop'
$root=Join-Path $PSScriptRoot '../content/past/private'
$excel=$null
$book=$null
try{
 $excel=New-Object -ComObject Excel.Application
 if($excel.Workbooks.Count -ne 0 -or $excel.Visible){$excel=$null;throw 'Excel instance not isolated'}
 $excel.AutomationSecurity=3
 $excel.DisplayAlerts=$false
 $excel.EnableEvents=$false
 $book=$excel.Workbooks.Add(-4167)
 $s=$book.Worksheets.Item(1)
 $cell=$s.Range('H1')
 $cell.ColumnWidth=64
 $formats='0.00','#.##','#,##0,','0.00%','000000','???,???','#.00','#,##0.0','yyyy-mmmm','yyyy.mmm','#.0','#.#','?/?','0','[>5]"▲";"▼"','[>=10000]#"만"####"원";#"원"','@ "귀중"','#,##0.00','#%','0.0E+00','@ "판매량"','#.#0','#,###,"천원"','#,##0.','???.???'
 $tests=Get-Content (Join-Path $root 'visual_inputs.json') -Raw -Encoding UTF8 | ConvertFrom-Json
 $result=foreach($case in $tests.formats){
  $cell.Clear() | Out-Null
  if($case.value -is [string]){
   $cell.NumberFormat='@'
   if($case.value -match '^[=+@-]'){throw 'invalid text'}
   $cell.Value2=$case.value
  }else{$cell.Value2=[double]$case.value}
  $cell.NumberFormat=$formats[$case.index]
  [pscustomobject]@{index=$case.index;code=$formats[$case.index];value=$cell.Value2;text=$cell.Text}
 }
 $target=$s.Range('A2:C5')
 $rules='=$B2+$C2<=170','=B$2+C$2<=170','=$B$2+$C$2<=170','=B2+C2<=170','=MOD(ROW(),2)=0','=MOD(COLUMN(),2)=0'
 $highlights=foreach($scores in $tests.tables){
  for($j=0;$j -lt 4;$j++){
   $s.Cells.Item(2+$j,2).Value2=[double]$scores.b[$j]
   $s.Cells.Item(2+$j,3).Value2=[double]$scores.c[$j]
  }
  foreach($rule in $rules){
   $target.FormatConditions.Delete()
   $cond=$target.FormatConditions.Add(2,1,$rule)
   $cond.Interior.Color=65535
   $s.Calculate()
   $mask=foreach($r in 2..5){
    $line=foreach($c in 1..3){[int]($s.Cells.Item($r,$c).DisplayFormat.Interior.Color -eq 65535)}
    $line -join ''
   }
   [pscustomobject]@{rule=$rule;rows=$mask}
  }
 }
 $target.FormatConditions.Delete()
 $s.Range('A1').Value2='반'
 $s.Range('B1').Value2='남'
 $s.Range('C1').Value2='여'
 for($r=2;$r -le 6;$r++){
  $s.Cells.Item($r,1).Value2="Group $r"
  $s.Cells.Item($r,2).Value2=[double]$tests.chart.b[$r-2]
  $s.Cells.Item($r,3).Value2=[double]$tests.chart.c[$r-2]
 }
 $chart=$s.ChartObjects().Add(300,20,500,300).Chart
 $chart.ChartType=51
 $chart.SetSourceData($s.Range('A1:C6'),2)
 $series=foreach($plot in 2,1){
  $chart.PlotBy=$plot
  $g=$chart.ChartGroups(1)
  foreach($gap in 0,150,500){
   $g.GapWidth=$gap
   foreach($o in -100,0,100){
    $g.Overlap=$o
    [pscustomobject]@{plot=$plot;gap=$g.GapWidth;overlap=$g.Overlap;series=$chart.SeriesCollection().Count;points=$chart.SeriesCollection(1).Points().Count}
   }
  }
 }
 [pscustomobject]@{version="$($excel.Version).$($excel.Build)";formats=$result;highlights=$highlights;chart=$series} | ConvertTo-Json -Depth 6 | Set-Content -Encoding utf8 (Join-Path $root 'visual_results.json')
 Write-Output "format $($result.Count) rules $($highlights.Count) charts $($series.Count)"
}finally{
 if($null -ne $book){$book.Close($false)}
 if($null -ne $excel){$excel.Quit()}
}
