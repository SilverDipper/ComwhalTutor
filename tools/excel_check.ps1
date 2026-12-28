# Developer-only offline check. No existing documents, external references or macros.
$ErrorActionPreference='Stop'
$base=Join-Path $PSScriptRoot '../content/past/private'
$digest=(Get-FileHash (Join-Path $base 'cases.json')).Hash
$cases=Get-Content -LiteralPath (Join-Path $base 'cases.json') -Encoding UTF8 -Raw | ConvertFrom-Json
$results=[Collections.Generic.List[object]]::new()
function Assert-LocalFormula([string]$s) {
 if ($s.Length -gt 400 -or $s -notmatch '^=') { throw 'invalid formula' }
 $rest=$s -creplace '"(?:[^"]|"")*"', '0'
 $rest=$rest -ireplace '\b(?:ABS|AND|AVERAGE|AVERAGEA|AVERAGEIF|CHOOSE|COLUMN|COUNT|COUNTA|COUNTBLANK|COUNTIF|COUNTIFS|DATE|DAVERAGE|DAY|DAYS|DCOUNT|DCOUNTA|DMAX|DMIN|DSUM|EDATE|EOMONTH|EVEN|FIND|HLOOKUP|IF|IFERROR|INDEX|INT|LARGE|LEFT|LEN|LOOKUP|LOWER|MATCH|MAX|MEDIAN|MID|MIN|MOD|MODE|MODE\.SNGL|MONTH|NOT|NOW|ODD|OFFSET|OR|PI|PMT|POWER|PRODUCT|PROPER|RANK|RANK\.EQ|REPT|REPLACE|RIGHT|ROUND|ROUNDDOWN|ROUNDUP|ROW|SEARCH|SMALL|SQRT|SUBSTITUTE|SUBTOTAL|SUM|SUMIF|SUMIFS|SUMPRODUCT|TODAY|TRIM|TRUNC|UPPER|VALUE|VLOOKUP|WEEKDAY|YEAR)(?=\()', ''
 $rest=$rest -ireplace '\b(TRUE|FALSE)\b','0' -ireplace '\$?[A-Z]{1,2}\$?[1-9][0-9]{0,3}(?![0-9(])','0'
 if ($rest -match '[^0-9=(),: +*/%&^.<>-]') {throw "Unsupported: $rest"}
}
$excel=$null
$book=$null
try {
 $excel=New-Object -ComObject Excel.Application
 if($excel.Workbooks.Count -ne 0 -or $excel.Visible){$excel=$null;throw 'Excel instance not isolated'}
 $excel.AutomationSecurity=3
 $excel.DisplayAlerts=$false
 $excel.EnableEvents=$false
 $excel.ScreenUpdating=$false
 $book=$excel.Workbooks.Add(-4167)
 $sheet=$book.Worksheets.Item(1)
 $version="$($excel.Version).$($excel.Build)"
 $excel.Calculation=-4135
 foreach($case in $cases){
  if($sheet.AutoFilterMode){$sheet.AutoFilterMode=$false}
  $sheet.Rows.Item(3).Hidden=$false
  $sheet.UsedRange.Clear() | Out-Null
  foreach($cell in $case.data.PSObject.Properties){
   if ($cell.Name -notmatch '^[A-Z]{1,2}[1-9][0-9]{0,2}$'){throw 'invalid address'}
   $range=$sheet.Range($cell.Name)
   $v=$cell.Value
   if($null -eq $v){continue}
   if($v -is [string]){
    if($v.StartsWith('=')){Assert-LocalFormula $v;$range.Formula=$v}
    else{$range.NumberFormat='@';$range.Value2=$v}
   }else{$range.Value2=[double]$v}
  }
  $dest=$sheet.Range('AZ1')
  if($case.atE4){$dest=$sheet.Range('E4')}
  $dest.ColumnWidth=90

  $errorText=''
  try {
   if($case.threeD){
    foreach($entry in @('Last','Feb','Inserted','First')){
     $part=$book.Worksheets.Add()
     $part.Name=$entry
     $part.Range('B2').Value2=[double](@{First=10;Inserted=5;Feb=20;Last=30}[$entry])
    }
    $dest.Formula='=SUM(First:Last!B2)'
   }else{
    Assert-LocalFormula $case.formula
    $dest.Formula=$case.formula
   }
   if($case.filter){
    if($case.filter -ne 'manual'){
     $sheet.Range('B1:B5').AutoFilter(1,'<>30') | Out-Null
    }
    if($case.filter -ne 'only'){$sheet.Rows.Item(3).Hidden=$true}
    $excel.CalculateFull()
   }
   if($case.copy){
    Assert-LocalFormula $case.formula
    if($case.copy -notmatch '^[A-Z][1-9]:[A-Z][1-9]$'){throw 'invalid copy range'}
    $block=$sheet.Range($case.copy)
    $block.Cells.Item(1,1).Formula=$case.formula
    if($block.Columns.Count -gt 1){$block.FillRight() | Out-Null}
    if($block.Rows.Count -gt 1){$block.FillDown() | Out-Null}
    $dest=$block.Cells.Item($block.Rows.Count,$block.Columns.Count)
   }
   $sheet.Calculate()
   $val=$dest.Value2
   $display=$dest.Text
   if($case.copy){$display=$dest.Formula}
  }catch{$errorText=$_.Exception.Message;$val=$null;$display=''}
  $results.Add([pscustomobject]@{id=$case.id;value=$val;display=$display;error=$errorText})
 }
 if($digest -ne (Get-FileHash (Join-Path $base 'cases.json')).Hash){throw 'Cases changed during run'}
 [pscustomobject]@{hash=$digest;version=$version;date=(Get-Date -Format s);results=$results}|ConvertTo-Json -Depth 6|Set-Content -Encoding UTF8 -LiteralPath (Join-Path $base 'excel_results.json')
 Write-Output "Excel $version : $($results.Count) calculations"
}finally{
 if($null -ne $book){$book.Close($false)}
 if($null -ne $excel){$excel.Quit()}
}
