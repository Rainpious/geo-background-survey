[CmdletBinding()]
param(
    [Parameter(Mandatory)] $Document,
    [Parameter(Mandatory)] [AllowEmptyCollection()] [int[]] $TableIndex
)
$ErrorActionPreference = 'Stop'
$tables = $Document.Tables
$indices = @($TableIndex | Select-Object -Unique)
foreach ($index in $indices) {
    if ($index -lt 1 -or $index -gt $tables.Count) {
        throw "Table index $index is outside the document's table collection (count $($tables.Count))."
    }
}
foreach ($index in $indices) {
    $table = $tables.Item($index)
    $table.AutoFitBehavior(1) # wdAutoFitContent
    $table.AutoFitBehavior(2) # wdAutoFitWindow
}
