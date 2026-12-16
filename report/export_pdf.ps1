# Exports the report to PDF using Microsoft Word.
#   powershell -ExecutionPolicy Bypass -File report\export_pdf.ps1 [input.docx] [output.pdf]
param(
    [string]$Docx = "$PSScriptRoot\P08_Othello_Technical_Report.docx",
    [string]$Pdf  = "$PSScriptRoot\P08_Othello_Technical_Report.pdf"
)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    $doc = $word.Documents.Open((Resolve-Path $Docx).Path, $false, $true)
    $doc.SaveAs2($Pdf, 17)          # 17 = PDF
    $doc.Close($false)
    Write-Output "saved $Pdf"
} finally {
    $word.Quit()
}
