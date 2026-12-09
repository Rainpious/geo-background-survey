[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$Docx,[Parameter(Mandatory=$true)][string]$Pdf,[string]$Profile,[int[]]$DataTableIndex)
$ErrorActionPreference='Stop'
if(-not $Profile){$Profile=Join-Path $PSScriptRoot '../assets/style-profile.json'}
$styleConfig=Get-Content -LiteralPath $Profile -Raw -Encoding UTF8 | ConvertFrom-Json
$tocConfig=$styleConfig.toc
if($null -eq $tocConfig){throw 'Missing toc configuration in style profile'}
$reportPath=(Resolve-Path -LiteralPath $Docx).Path
$pdfPath=[System.IO.Path]::GetFullPath($Pdf)
if([System.IO.Path]::GetExtension($reportPath) -ne '.docx'){throw 'Expected .docx input'}
if([System.IO.Path]::GetExtension($pdfPath) -ne '.pdf'){throw 'Expected .pdf output'}
if(Test-Path -LiteralPath $pdfPath){Copy-Item -LiteralPath $pdfPath -Destination ($pdfPath+'.previous') -Force}
$word=$null
$report=$null
try {
 $word=New-Object -ComObject Word.Application
 $word.Visible=$false
 $word.DisplayAlerts=0
 $report=$word.Documents.Open($reportPath)
 # The series builder marks its data tables with a header row and enables
 # AutoFit only when no column widths were supplied. External templates may
 # specify the intended data tables explicitly, including initially fixed ones.
 if(-not $PSBoundParameters.ContainsKey('DataTableIndex')){
  $DataTableIndex=@(
   for($i=1;$i -le $report.Tables.Count;$i++){
    $table=$report.Tables.Item($i)
    if($report.TablesOfContents.Count -gt 0 -and $table.Range.Start -lt $report.TablesOfContents.Item(1).Range.End){continue}
    if(-not $table.AllowAutoFit){continue}
    # Reading the header flag from the first cell's XML also works with vertically merged rows.
    $cellXml=[xml]$table.Range.Cells.Item(1).Range.WordOpenXML
    $ns=[System.Xml.XmlNamespaceManager]::new($cellXml.NameTable)
    $ns.AddNamespace('w','http://schemas.openxmlformats.org/wordprocessingml/2006/main')
    $header=$cellXml.SelectSingleNode('(//w:document/w:body//w:tbl)[1]/w:tr[1]/w:trPr/w:tblHeader',$ns)
    if($null -ne $header -and $header.GetAttribute('val',$ns.LookupNamespace('w')) -notin @('false','0','off')){$i}
   }
  )
 }
 if($DataTableIndex.Count -gt 0){
  & (Join-Path $PSScriptRoot 'fit-data-tables.ps1') -Document $report -TableIndex $DataTableIndex
 }
 $report.Fields.Update()|Out-Null
 if($report.TablesOfContents.Count -eq 0){throw 'No TOC field found'}
 # Word can replace newly created TOC styles during the first update.
 # Address the real built-in styles by ID, not by localized display name.
 $toc=$report.TablesOfContents.Item(1)
 $toc.Update()
 $textWidth=$report.PageSetup.PageWidth-$report.PageSetup.LeftMargin-$report.PageSetup.RightMargin
 foreach($sid in @(-20,-21)){
  $s=$report.Styles.Item($sid)
  $s.Font.Name=$tocConfig.font;$s.Font.NameFarEast=$tocConfig.font
  $s.Font.Size=$tocConfig.size_pt;$s.Font.Bold=0;$s.Font.Italic=0
  $pf=$s.ParagraphFormat
  $pf.LineSpacingRule=4;$pf.LineSpacing=$tocConfig.line_pt
  $pf.SpaceBefore=$(if($sid -eq -20){$tocConfig.chapter_before_pt}else{0});$pf.SpaceAfter=0
  $pf.LeftIndent=$(if($sid -eq -21){$tocConfig.section_indent_pt}else{0})
  $pf.FirstLineIndent=0;$pf.RightIndent=0
  $pf.PageBreakBefore=0;$pf.KeepTogether=-1;$pf.WidowControl=-1
  $pf.KeepWithNext=0
  $pf.TabStops.ClearAll();$pf.TabStops.Add($textWidth,2,1)|Out-Null
 }
 $tocRange=$toc.Range
 $tocRange.Font.NameFarEast=$tocConfig.font
 $tocRange.Font.Name=$tocConfig.font
 $tocRange.Font.Size=$tocConfig.size_pt
 $tocRange.Font.Bold=0;$tocRange.Font.Italic=0
 $tocRange.ParagraphFormat.SpaceBefore=0
 $tocRange.ParagraphFormat.SpaceAfter=0
 $tocRange.ParagraphFormat.LineSpacingRule=4
 $tocRange.ParagraphFormat.LineSpacing=$tocConfig.line_pt
 $tocRange.ParagraphFormat.PageBreakBefore=0
 $tocRange.ParagraphFormat.KeepTogether=-1
 $tocRange.ParagraphFormat.KeepWithNext=0
 for($i=1;$i -le $tocRange.Paragraphs.Count;$i++){
  $p=$tocRange.Paragraphs.Item($i)
  $level=$p.Style.NameLocal
  if($level -eq $report.Styles.Item(-20).NameLocal){
   $p.Format.SpaceBefore=$tocConfig.chapter_before_pt
   $p.Format.LeftIndent=0
   if($i -lt $tocRange.Paragraphs.Count -and $tocRange.Paragraphs.Item($i+1).Style.NameLocal -eq $report.Styles.Item(-21).NameLocal){$p.Format.KeepWithNext=-1}
  }else{$p.Format.LeftIndent=$tocConfig.section_indent_pt}
  $p.Format.FirstLineIndent=0;$p.Format.RightIndent=0
  $p.Format.TabStops.ClearAll();$p.Format.TabStops.Add($textWidth,2,1)|Out-Null
 }
 # A blank section-break carrier after the TOC must not create a blank page.
 $tail=$report.Range($toc.Range.End,$toc.Range.Sections.Item(1).Range.End)
 foreach($p in $tail.Paragraphs){
  if(($p.Range.Text -replace '[\r\n\f\s]','').Length -eq 0){
   $p.Range.Font.Size=1;$p.Format.LineSpacingRule=4;$p.Format.LineSpacing=1
   $p.Format.SpaceBefore=0;$p.Format.SpaceAfter=0
   $p.Format.KeepWithNext=0;$p.Format.KeepTogether=0;$p.Format.PageBreakBefore=0
  }
 }
 $report.Repaginate()
 $toc.UpdatePageNumbers()
 foreach($field in $report.Fields){if($field.Type -eq 26){$field.Update()|Out-Null}}
 $report.Save()
 $report.ExportAsFixedFormat($pdfPath,17)
 Write-Output "EXPORTED $pdfPath"
} finally {
 if($null -ne $report){$report.Close(0)}
 if($null -ne $word){$word.Quit()}
}
