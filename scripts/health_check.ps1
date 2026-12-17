$report = Join-Path $PSScriptRoot "../reports/health_$(Get-Date -Format yyyyMMdd_HHmmss).txt"
& {
    hostname
    Get-CimInstance Win32_OperatingSystem | Select-Object Caption,LastBootUpTime,TotalVisibleMemorySize,FreePhysicalMemory
    Get-CimInstance Win32_Processor | Select-Object LoadPercentage
    Get-PSDrive -PSProvider FileSystem
    Get-Process | Sort-Object CPU -Descending | Select-Object -First 15 Name,Id,CPU,WorkingSet
    Get-NetAdapter
    Get-Service -Name sshd,nginx,MySQL* -ErrorAction Continue
    Get-WinEvent -FilterHashtable @{LogName='System';Level=2} -MaxEvents 15
} *>&1 | Out-File $report
Write-Output $report
