param([Parameter(Mandatory=$true)][string]$Scratch)
# Validate only the authored workbook in a private Excel process. Do not save trial edits.
$ErrorActionPreference='Stop'
$path=(Get-Item -LiteralPath (Join-Path $PSScriptRoot 'Depth650.xlsx')).FullName
$weights=Import-Csv -LiteralPath (Join-Path $PSScriptRoot '../Build/MassChange.csv')
$mass0=0.0-[double]$weights[0].mass_change_t
$mass6=0.0-[double]$weights[6].mass_change_t
$target=(Get-Item -LiteralPath $Scratch).FullName
$before=(Get-FileHash -LiteralPath $path).Hash
$existing=@(Get-Process -Name EXCEL -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
$excel=$null
$book=$null
$owns=$false
try {
    $excel=New-Object -ComObject Excel.Application
    $created=@(Get-Process -Name EXCEL | Where-Object { $_.Id -notin $existing })
    if($created.Count -ne 1 -or $excel.Workbooks.Count -ne 0 -or $excel.Visible) {
        throw 'Could not establish a new private Excel instance'
    }
    $owns=$true
    $excel.DisplayAlerts=$false
    $excel.AutomationSecurity=3
    $excel.EnableEvents=$false
    $book=$excel.Workbooks.Open($path,0,$true)
    if(-not $book.ReadOnly -or $book.RepairMode){throw 'Workbook did not open cleanly in read-only mode'}
    $excel.CalculateFullRebuild()
    $summary=$book.Worksheets.Item('Summary')
    $levels=$book.Worksheets.Item('Levels')
    function Assert-WidthCell($sheet,$address,$expected){
        $got=$sheet.Range($address).Value2
        if($null -eq $got -or [Math]::Abs([double]$got-$expected) -gt 0.00001){
            throw "$address supplied $got instead of $expected"
        }
    }
    Assert-WidthCell $summary 'B8' 750
    Assert-WidthCell $summary 'C8' 672
    Assert-WidthCell $summary 'H8' 28
    Assert-WidthCell $summary 'G17' ($mass0*9.81)
    Assert-WidthCell $summary 'I23' $mass6
    foreach ($tab in $book.Worksheets){
        $tab.Activate()
        $window=$excel.ActiveWindow
        if($tab.Name -ne 'Summary'){
            if(-not $window.FreezePanes -or $window.SplitRow -ne 7 -or $window.SplitColumn -lt 3){
                throw "$($tab.Name) missing freeze panes"
            }
            if($tab.Name -in @('Spans','Contacts') -and -not $tab.AutoFilterMode){
                throw "$($tab.Name) missing autofilter"
            }
        }
        if($tab.Name -in @('Summary','Levels','Revisions','Response')){
            $tab.ExportAsFixedFormat(0,(Join-Path $target ($tab.Name+'Print.pdf')))
        }
        Write-Output "Verified $($tab.Name) in Excel $($excel.Version)"
    }
    Assert-WidthCell ($book.Worksheets.Item('Revisions')) 'C36' 28
    Assert-WidthCell $levels 'Q32' 99.6
    Assert-WidthCell $levels 'P20' 3.8
    $old=[double]$levels.Range('D32').Value2
    $levels.Range('D32').Value2=$old+1
    $excel.Calculate()
    Assert-WidthCell $summary 'B8' 751
    Assert-WidthCell $summary 'C8' 673
    Assert-WidthCell $summary 'H8' 28
    $levels.Range('D32').Value2=$old
    $old=[double]$summary.Range('E17').Value2
    $summary.Range('E17').Value2=0.0
    $excel.Calculate()
    if($summary.Range('J17').Value2 -ne 'n.a.'){throw 'Zero denominator did not suppress undefined savings'}
    $summary.Range('E17').Value2=$old
    $old=[double]$summary.Range('F17').Value2
    $summary.Range('F17').Value2=$summary.Range('E17').Value2
    $excel.Calculate()
    Assert-WidthCell $summary 'J17' 0
    Assert-WidthCell $summary 'I17' 0
    $summary.Range('F17').Value2=$old
    $excel.CalculateFullRebuild()
    Assert-WidthCell $summary 'C8' 672
    Assert-WidthCell $summary 'I17' $mass0
    Write-Output 'Private Excel recalculation, linked count change, zero and unchanged weights, and restoration verified'
}
finally {
    if ($null -ne $book) { $book.Close($false) }
    if ($null -ne $excel) {
        if ($owns) {$excel.Quit()}
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($excel)
    }
}
if((Get-FileHash -LiteralPath $path).Hash -ne $before){throw 'Workbook was unexpectedly modified'}
