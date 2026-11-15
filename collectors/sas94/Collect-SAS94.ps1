#requires -Version 5.1
<#
.SYNOPSIS
Collects local Windows and SAS 9.4 evidence without changing the installation.
.DESCRIPTION
Run once on each Windows server. No Instructions.html, installer, service
control action, remote query, arbitrary script execution or raw configuration
copy is used. Unknown settings and arbitrary command-line arguments are omitted.
Dot-source this file to load its functions without starting a collection.
#>
[CmdletBinding()]
param(
    [string]$OutputRoot = (Join-Path ([IO.Path]::GetTempPath()) 'SAS94-collections'),
    [string[]]$SasHome = @(),
    [string[]]$ConfigRoot = @(),
    [switch]$SkipWindowsQueries,
    [ValidateRange(1,100000)][int]$MaxFiles = 3000,
    [ValidateRange(0,32)][int]$MaxDepth = 8,
    [ValidateRange(1024,67108864)][long]$MaxFileBytes = 8388608,
    [ValidateRange(1024,1073741824)][long]$MaxTotalBytes = 134217728
)

function Get-SAS94Hash {
    param([byte[]]$Bytes)
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($algorithm.ComputeHash($Bytes))).Replace('-', '').ToLowerInvariant() }
    finally { $algorithm.Dispose() }
}

function Get-SAS94Failure {
    param($ErrorRecord)
    $exception = $ErrorRecord.Exception
    $status = 'failed'
    if ($exception -is [UnauthorizedAccessException] -or $ErrorRecord.CategoryInfo.Category -eq 'PermissionDenied') { $status = 'access_denied' }
    elseif ($exception -is [Management.Automation.CommandNotFoundException]) { $status = 'command_unavailable' }
    elseif ($ErrorRecord.CategoryInfo.Category -eq 'ObjectNotFound' -or $exception -is [IO.FileNotFoundException] -or $exception -is [IO.DirectoryNotFoundException]) { $status = 'not_found' }
    # Exception messages can contain source content, arguments or credentials.
    return [pscustomobject]@{ status=$status; error_type=$exception.GetType().FullName; hresult=$exception.HResult }
}

function Test-SAS94LocalPath {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string]$Path, [switch]$RequireDirectory, [switch]$AllowMissing)
    try {
        if ($Path.StartsWith('\\') -or $Path.StartsWith('//') -or -not [IO.Path]::IsPathRooted($Path) -or
            ([Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT -and $Path -notmatch '^[A-Za-z]:[\\/]')) {
            return [pscustomobject]@{ allowed=$false; path=$Path; exists=$false; reason='absolute_local_path_required' }
        }
        $full = [IO.Path]::GetFullPath($Path)
        $cursor = $full
        $targetExists = $false
        $targetIsDirectory = $false
        $first = $true
        while ($cursor) {
            try {
                $item = Get-Item -LiteralPath $cursor -Force -ErrorAction Stop
                if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 -or
                    ($item.PSObject.Properties['LinkType'] -and $item.LinkType)) {
                    return [pscustomobject]@{ allowed=$false; path=$full; exists=$targetExists; reason='reparse_or_symbolic_link'; component=$cursor }
                }
                if ($first) { $targetExists=$true; $targetIsDirectory=[bool]$item.PSIsContainer }
            }
            catch {
                $failure = Get-SAS94Failure $_
                if ($failure.status -ne 'not_found' -or -not $AllowMissing) {
                    return [pscustomobject]@{ allowed=$false; path=$full; exists=$false; reason=$failure.status; error_type=$failure.error_type }
                }
            }
            $parent = [IO.Path]::GetDirectoryName($cursor.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar))
            if (-not $parent -or $parent -eq $cursor) { break }
            $cursor = $parent
            $first = $false
        }
        if ($RequireDirectory -and $targetExists -and -not $targetIsDirectory) {
            return [pscustomobject]@{ allowed=$false; path=$full; exists=$true; reason='not_a_directory' }
        }
        return [pscustomobject]@{ allowed=$true; path=$full; exists=$targetExists; reason='ok' }
    }
    catch { return [pscustomobject]@{ allowed=$false; path=$Path; exists=$false; reason='invalid_path'; error_type=$_.Exception.GetType().FullName } }
}

function Test-SAS94WithinPath {
    param([string]$Path, [string]$Root)
    $trimmed = $Root.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    return $Path.Equals($trimmed, [StringComparison]::OrdinalIgnoreCase) -or
        $Path.StartsWith($trimmed + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)
}

function Test-SAS94SecretKey {
    param([string]$Key)
    return $Key -match '(?i)password|passwd|(?:^|[._-])pwd(?:$|[._-])|secret|token|credential|private.?key|installation.?key|access.?key|connection.?string'
}

function Get-SAS94SafeValue {
    param([string]$Value)
    if ($null -eq $Value) { return $null }
    if ($Value.Length -gt 2048 -or $Value -match '[\r\n\x00]' -or
        $Value -match '(?i)(?:password|passwd|pwd|pass|secret|token|credential|private.?key|access.?key)\s*[:=]' -or
        $Value -match '(?i)[a-z][a-z0-9+.-]*://[^/\s]*@' -or
        $Value -match '^(?i)\s*(jdbc|odbc):' -or
        $Value -match '(?i)-----BEGIN .*PRIVATE KEY-----') { return $null }
    # Query strings and fragments can contain credentials with arbitrary names.
    if ($Value -match '^[a-zA-Z][a-zA-Z0-9+.-]*://') {
        if ($Value.Contains('?') -or $Value.Contains('#')) { return $null }
    }
    return $Value
}

function Get-SAS94SafeArguments {
    [CmdletBinding()]
    param([AllowEmptyString()][string]$CommandLine)
    if (-not $CommandLine) { return [pscustomobject]@{ executable=$null; options=@(); omitted_arguments=$false; source_sha256=$null } }
    $sourceHash = Get-SAS94Hash ([Text.Encoding]::UTF8.GetBytes($CommandLine))
    # Keep quoted segments inside tokens, including -config="path with spaces".
    $tokens = @([regex]::Matches($CommandLine, '(?:"[^"\r\n]*"|''[^''\r\n]*''|[^\s"''])+') | ForEach-Object { $_.Value })
    $executable = $null
    $cursor = 0
    if ($tokens.Count) {
        # Do not guess the executable boundary of an unquoted path with spaces.
        $candidate = $tokens[0].Trim('"', "'")
        if ($candidate -match '(?i)\.(exe|com|cmd|bat|ps1)$') { $executable=Get-SAS94SafeValue $candidate; $cursor=1 }
    }
    $options = [Collections.Generic.List[object]]::new()
    $omitted = 0
    for ($i=$cursor; $i -lt $tokens.Count; $i++) {
        $token = $tokens[$i]
        if ($token -match '^(?i)[-/](config|autoexec|logconfigloc|sasroot|work|utilloc|encoding|locale|memsize|sortsize|sumsize|cpucount)(?:=(.*))?$') {
            $key = $matches[1].ToLowerInvariant()
            $value = $null
            if ($matches.ContainsKey(2) -and $matches[2] -ne '') { $value=$matches[2] }
            elseif ($i+1 -lt $tokens.Count -and $tokens[$i+1] -notmatch '^[-/]') { $i++; $value=$tokens[$i] }
            if ($null -ne $value) {
                $safe = Get-SAS94SafeValue ($value.Trim('"', "'"))
                if ($null -ne $safe) { $options.Add([pscustomobject]@{ name=$key; value=$safe }); continue }
            }
            $omitted++
        }
        elseif ($token -match '^(?i)-X(?:ms|mx|ss)\d+[kmg]?$') { $options.Add([pscustomobject]@{ name='jvm_memory'; value=$token }) }
        elseif ($token -match '^(?i)-(no)?threads$') { $options.Add([pscustomobject]@{ name='threads'; value=$token }) }
        else { $omitted++ }
    }
    return [pscustomobject]@{ executable=$executable; options=@($options.ToArray()); omitted_arguments=($omitted -gt 0); omitted_token_count=$omitted; source_sha256=$sourceHash }
}

function Test-SAS94SettingAllowed {
    param([string]$Key)
    if (Test-SAS94SecretKey $Key) { return $false }
    if ($Key -match '^(?i)(SAS_HOME|SAS_INSTALLATION_DATA|CUSTOMIZED_PLAN_PATH|MACHINE_SELECTION|CONFIGURATION_DIRECTORY|CONFIGURATION_LEVEL)$') { return $true }
    if ($Key -match '^(?i)(config|autoexec|logconfigloc|sasroot|work|utilloc|memsize|sortsize|sumsize|cpucount|threads|encoding|locale|metaserver|metaport|metarepository)$') { return $true }
    if ($Key -match '(?i)(?:^|[._-])(dir|directory|path|location|file|filename|port|hostname|protocol|retention|schedule)(?:$|[._-])') { return $true }
    if ($Key -match '(?i)(?:service|group|server|component)\.name$|(?:^|\.)host\.name$|^os\.localhost\.|(?:authentication|dataserver)\.type$|\.service\.dependencies$') { return $true }
    return $false
}

function Read-SAS94SafeBytes {
    param([string]$Path, [long]$Limit=8388608, [ref]$ReadCount)
    if ($null -ne $ReadCount) { $ReadCount.Value=[long]0 }
    $check = Test-SAS94LocalPath -Path $Path
    if (-not $check.allowed -or -not $check.exists) { throw 'Source path was rejected.' }
    $item = Get-Item -LiteralPath $check.path -Force -ErrorAction Stop
    if ($item.PSIsContainer -or $item.Length -gt $Limit) { throw 'Source is not a bounded regular file.' }
    $stream=$null; $copy=$null
    try {
        $stream=[IO.File]::Open($check.path,[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
        if ($stream.Length -gt $Limit) { throw 'Source exceeded the byte limit before reading.' }
        $copy=[IO.MemoryStream]::new()
        $buffer=New-Object byte[] 65536
        while ($copy.Length -lt $Limit) {
            # A failed/growing read still counts against the total I/O budget.
            $remaining=$Limit-$copy.Length
            $read=$stream.Read($buffer,0,[int][Math]::Min($buffer.Length,$remaining))
            if ($read -eq 0) { break }
            if ($null -ne $ReadCount) { $ReadCount.Value+=$read }
            $copy.Write($buffer,0,$read)
        }
        if ($stream.Length -gt $Limit) { throw 'Source exceeded the byte limit while reading.' }
        return ,($copy.ToArray())
    }
    finally { if($copy){$copy.Dispose()}; if($stream){$stream.Dispose()} }
}

function Remove-SAS94SourceComments {
    param([string]$Text, [switch]$SasStatements)
    # Preserve newlines/source line numbers and quoted paths. Comments are not
    # configuration, and can contain credentials or misleading sample settings.
    $result=[Text.StringBuilder]::new(); $quote=[char]0; $block=$false; $statementComment=$false; $statementStart=$true
    for ($i=0; $i -lt $Text.Length; $i++) {
        $ch=$Text[$i]; $next=if($i+1 -lt $Text.Length){$Text[$i+1]}else{[char]0}
        if ($block) {
            if ($ch -eq '*' -and $next -eq '/') { [void]$result.Append('  '); $i++; $block=$false }
            elseif ($ch -eq "`r" -or $ch -eq "`n") { [void]$result.Append($ch) }
            else { [void]$result.Append(' ') }
        }
        elseif ($statementComment) {
            if ($ch -eq ';') { $statementComment=$false; $statementStart=$true }
            if ($ch -eq "`r" -or $ch -eq "`n") { [void]$result.Append($ch) } else { [void]$result.Append(' ') }
        }
        elseif ($quote -ne [char]0) {
            [void]$result.Append($ch)
            if ($ch -eq $quote) {
                if ($next -eq $quote) { [void]$result.Append($next); $i++ } else { $quote=[char]0 }
            }
        }
        elseif ($ch -eq '/' -and $next -eq '*') { [void]$result.Append('  '); $i++; $block=$true }
        elseif ($SasStatements -and (($statementStart -and $ch -eq '*') -or ($ch -eq '%' -and $next -eq '*'))) {
            $statementComment=$true; [void]$result.Append(' ')
            if($ch -eq '%'){[void]$result.Append(' ');$i++}
        }
        else {
            [void]$result.Append($ch)
            if ($ch -eq [char]34 -or $ch -eq [char]39) { $quote=$ch }
            if ($ch -eq ';') { $statementStart=$true } elseif (-not [char]::IsWhiteSpace($ch)) { $statementStart=$false }
        }
    }
    return $result.ToString()
}

function ConvertFrom-SAS94Bytes {
    param([byte[]]$Bytes)
    $stream = [IO.MemoryStream]::new($Bytes, $false)
    $reader = [IO.StreamReader]::new($stream, [Text.UTF8Encoding]::new($false, $true), $true)
    try { return $reader.ReadToEnd() } finally { $reader.Dispose(); $stream.Dispose() }
}

function Get-SAS94Configuration {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string]$Path, [string]$SourceId, [byte[]]$Bytes)
    if ($null -eq $Bytes) { $Bytes=Read-SAS94SafeBytes -Path $Path }
    $records = [Collections.Generic.List[object]]::new()
    $references = [Collections.Generic.List[object]]::new()
    $omitted = 0
    $extension = [IO.Path]::GetExtension($Path).ToLowerInvariant()
    if ([IO.Path]::GetFileName($Path) -ieq 'Instructions.html') { throw 'Instructions.html is not a collection source.' }
    if ($extension -eq '.xml') {
        $settings = [Xml.XmlReaderSettings]::new()
        $settings.DtdProcessing=[Xml.DtdProcessing]::Prohibit
        $settings.XmlResolver=$null
        $settings.MaxCharactersInDocument=16777216
        $stream = [IO.MemoryStream]::new($Bytes,$false)
        $reader = $null
        try {
            $reader=[Xml.XmlReader]::Create($stream,$settings)
            $doc=[Xml.XmlDocument]::new(); $doc.XmlResolver=$null; $doc.Load($reader)
            foreach ($node in $doc.SelectNodes('//*[@name and (@value or @data)]')) {
                $key=$node.GetAttribute('name')
                $value=if ($node.HasAttribute('value')) { $node.GetAttribute('value') } else { $node.GetAttribute('data') }
                $safe=Get-SAS94SafeValue $value
                if ((Test-SAS94SettingAllowed $key) -and $null -ne $safe) {
                    $records.Add([pscustomobject]@{ source_id=$SourceId; locator=('element:'+$node.Name+'/@name='+$key); key=$key; value=$safe; evidence='file_configuration' })
                } else { $omitted++ }
            }
            # Logging appenders and Tomcat connectors expose explicit owners.
            foreach ($node in $doc.SelectNodes('//*[local-name()="appender"]')) {
                $owner=Get-SAS94SafeValue $node.GetAttribute('name')
                foreach ($param in $node.SelectNodes('.//*[@name and (@value or @data)]')) {
                    $key=$param.GetAttribute('name')
                    if ($key -notmatch '^(?i)(File|FileName|FileNamePattern|FileNamePrefix|LogFile)$') { continue }
                    $safe=Get-SAS94SafeValue $param.GetAttribute('value')
                    if ($null -ne $safe) { $references.Add([pscustomobject]@{ source_id=$SourceId; relation='logging_appender_file'; owner=$owner; target=$safe; locator=$key }) }
                }
            }
            foreach ($node in $doc.SelectNodes('//*[local-name()="Connector"]')) {
                foreach ($key in @('port','protocol','address','redirectPort','scheme','secure')) {
                    if ($node.HasAttribute($key)) {
                        $safe=Get-SAS94SafeValue $node.GetAttribute($key)
                        if ($null -ne $safe) { $records.Add([pscustomobject]@{ source_id=$SourceId; locator='Connector/@'+$key; key=$key; value=$safe; evidence='connector_configuration' }) }
                    }
                }
            }
        }
        catch { throw 'Configuration XML could not be parsed safely.' }
        finally { if ($reader) { $reader.Dispose() }; $stream.Dispose() }
    }
    else {
        $text=ConvertFrom-SAS94Bytes $Bytes
        if ($extension -in @('.cfg','.sas')) { $text=Remove-SAS94SourceComments -Text $text -SasStatements:($extension -eq '.sas') }
        $lines=$text -split '\r?\n'
        for ($i=0; $i -lt $lines.Count; $i++) {
            $line=$lines[$i].Trim()
            if (-not $line -or $line.StartsWith('#') -or $line.StartsWith('!') -or $line.StartsWith(';')) { continue }
            $key=$null; $value=$null
            if ($extension -eq '.cfg' -and $line -match '^-(?<key>[A-Za-z][\w]*)\s+(?<value>.+)$') { $key=$matches.key; $value=$matches.value }
            elseif ($extension -in @('.properties','.ini','.response') -and $line -match '^(?<key>[^=:#\s]+)\s*[=:]\s*(?<value>.*)$') { $key=$matches.key; $value=$matches.value }
            elseif ($extension -eq '.sas' -and $line -match '^(?i)%include\s+["''](?<value>[^"'']+)["'']\s*;') {
                $key='include'; $value=$matches.value
                $safe=Get-SAS94SafeValue $value
                if ($null -ne $safe) { $references.Add([pscustomobject]@{ source_id=$SourceId; relation='sas_include'; owner=$Path; target=$safe; line=$i+1; resolution='not_executed' }) }
                continue
            }
            elseif ($extension -eq '.sas' -and $line -match '^(?i)libname\s+(?<libref>\w+)\s+(?:base\s+)?["''](?<value>[^"'']+)["'']\s*;') {
                $safe=Get-SAS94SafeValue $matches.value
                if ($null -ne $safe) { $references.Add([pscustomobject]@{ source_id=$SourceId; relation='literal_base_library'; owner=$matches.libref; target=$safe; line=$i+1; resolution='not_executed' }) }
                continue
            }
            else { if ($line -match '=|^-|^%|^(?i)libname') { $omitted++ }; continue }
            if ($extension -eq '.cfg') {
                # A supported SAS option has one literal value. Do not export
                # trailing comments, additional options or arbitrary source.
                $valueMatch=[regex]::Match($value,'^(?:"(?<quoted>[^"]*)"|''(?<single>[^'']*)''|(?<plain>[^\s;]+))')
                if (-not $valueMatch.Success) { $omitted++; continue }
                if ($value.Substring($valueMatch.Length).Trim()) { $omitted++ }
                $value=if($valueMatch.Groups['quoted'].Success){$valueMatch.Groups['quoted'].Value}elseif($valueMatch.Groups['single'].Success){$valueMatch.Groups['single'].Value}else{$valueMatch.Groups['plain'].Value}
            }
            $safe=Get-SAS94SafeValue ($value.Trim().Trim('"', "'"))
            if ((Test-SAS94SettingAllowed $key) -and $null -ne $safe) {
                $records.Add([pscustomobject]@{ source_id=$SourceId; line=$i+1; key=$key; value=$safe; evidence='file_configuration' })
                if ($key -match '^(?i)(config|autoexec|logconfigloc)$') {
                    $references.Add([pscustomobject]@{ source_id=$SourceId; relation=('sas_'+$key.ToLowerInvariant()); owner=$Path; target=$safe; line=$i+1; resolution='not_executed' })
                }
            } else { $omitted++ }
        }
    }
    return [pscustomobject]@{ records=@($records.ToArray()); references=@($references.ToArray()); omitted_settings=$omitted; policy='allowlisted values only; includes are recorded, never executed' }
}

function Get-SAS94DeploymentRegistry {
    [CmdletBinding()]
    param([Parameter(Mandatory=$true)][string]$Path, [string]$SourceId, [byte[]]$Bytes)
    if ($null -eq $Bytes) { $Bytes=Read-SAS94SafeBytes -Path $Path }
    $settings=[Xml.XmlReaderSettings]::new(); $settings.DtdProcessing=[Xml.DtdProcessing]::Prohibit
    $settings.XmlResolver=$null; $settings.MaxCharactersInDocument=16777216
    $stream=[IO.MemoryStream]::new($Bytes,$false); $reader=$null
    $common=[Collections.Generic.List[object]]::new(); $products=[Collections.Generic.List[object]]::new()
    $maintenance=[Collections.Generic.List[object]]::new(); $configurations=[Collections.Generic.List[object]]::new()
    try {
        $reader=[Xml.XmlReader]::Create($stream,$settings)
        $doc=[Xml.XmlDocument]::new(); $doc.XmlResolver=$null; $doc.Load($reader)
        if ($doc.DocumentElement.Name -ne 'Registry') { throw 'Not a SAS deployment registry.' }
        foreach ($node in $doc.SelectNodes('/Registry/Key[@name="Machine"]/Key[@name="COMMON"]/Value')) {
            $key=$node.GetAttribute('name')
            if ($key -in @('sashome','install_user','last_order')) {
                $safe=Get-SAS94SafeValue $node.GetAttribute('data')
                if ($null -ne $safe) { $common.Add([pscustomobject]@{ key=$key; value=$safe }) }
            }
        }
        foreach ($node in $doc.SelectNodes('/Registry/Key[@name="Machine"]/Key[@name="CONFIG"]/Key')) {
            foreach ($valueNode in $node.SelectNodes('Value[@name="location"]')) {
                $safe=Get-SAS94SafeValue $valueNode.GetAttribute('data')
                if ($null -ne $safe) { $configurations.Add([pscustomobject]@{ name=$node.GetAttribute('name'); location=$safe }) }
            }
        }
        foreach ($node in $doc.SelectNodes('/Registry/Key[@name="Machine"]/Key[@name="INSTALL"]/Key/Key/Key')) {
            $product=[ordered]@{ product_id=$node.ParentNode.GetAttribute('name'); version=$node.GetAttribute('name'); platform=$node.ParentNode.ParentNode.GetAttribute('name') }
            foreach ($key in @('displayname','location','order','status','timestamp','logfile')) {
                $valueNode=$node.SelectSingleNode('Value[@name="'+$key+'"]')
                if ($valueNode) { $product[$key]=Get-SAS94SafeValue $valueNode.GetAttribute('data') }
            }
            $products.Add([pscustomobject]$product)
            foreach ($item in $node.SelectNodes('Key[@name="maintenance"]/Key')) {
                $row=[ordered]@{ product_id=$product.product_id; product_version=$product.version; sequence=$item.GetAttribute('name') }
                foreach ($key in @('id','displayname','status')) {
                    $valueNode=$item.SelectSingleNode('Value[@name="'+$key+'"]')
                    if ($valueNode) { $row[$key]=Get-SAS94SafeValue $valueNode.GetAttribute('data') }
                }
                $maintenance.Add([pscustomobject]$row)
            }
        }
    }
    catch { throw 'Deployment registry XML could not be parsed safely.' }
    finally { if ($reader) { $reader.Dispose() }; $stream.Dispose() }
    return [pscustomobject]@{ source_id=$SourceId; common=@($common.ToArray()); configurations=@($configurations.ToArray()); products=@($products.ToArray()); maintenance=@($maintenance.ToArray());
        interpretation='Registry records at the observed path; status codes retained without interpreting success. Collection host does not prove the historical origin of a copied file.' }
}

function Invoke-SAS94Probe {
    param([string]$Name, [scriptblock]$Action)
    $started=[DateTime]::UtcNow.ToString('o')
    try { $data=@(& $Action); return [pscustomobject]@{ name=$Name; status='collected'; collected_utc=$started; records=$data; count=$data.Count } }
    catch { $failure=Get-SAS94Failure $_; return [pscustomobject]@{ name=$Name; status=$failure.status; collected_utc=$started; records=@(); count=0; error_type=$failure.error_type; hresult=$failure.hresult } }
}

function Get-SAS94WindowsProbes {
    $probes=[Collections.Generic.List[object]]::new()
    $probes.Add((Invoke-SAS94Probe 'computer_system' { Get-CimInstance Win32_ComputerSystem -ErrorAction Stop | Select-Object Name,DNSHostName,Domain,PartOfDomain,Manufacturer,Model,NumberOfProcessors,NumberOfLogicalProcessors,TotalPhysicalMemory }))
    $probes.Add((Invoke-SAS94Probe 'processors' { Get-CimInstance Win32_Processor -ErrorAction Stop | Select-Object DeviceID,Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed }))
    $probes.Add((Invoke-SAS94Probe 'operating_system' { Get-CimInstance Win32_OperatingSystem -ErrorAction Stop | Select-Object CSName,Caption,Version,BuildNumber,OSArchitecture,LastBootUpTime }))
    $probes.Add((Invoke-SAS94Probe 'volumes' { Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' -ErrorAction Stop | Select-Object DeviceID,VolumeName,FileSystem,Size,FreeSpace }))
    $probes.Add((Invoke-SAS94Probe 'ip_addresses' { Get-NetIPAddress -ErrorAction Stop | Select-Object InterfaceAlias,InterfaceIndex,AddressFamily,IPAddress,PrefixLength,AddressState }))
    $probes.Add((Invoke-SAS94Probe 'services' {
        foreach ($service in @(Get-CimInstance Win32_Service -ErrorAction Stop)) {
            $arguments=Get-SAS94SafeArguments $service.PathName
            [pscustomobject]@{ name=$service.Name; display_name=$service.DisplayName; state=$service.State; start_mode=$service.StartMode; run_as=$service.StartName;
                process_id=$service.ProcessId; executable=$arguments.executable; allowed_arguments=$arguments.options; omitted_arguments=$arguments.omitted_arguments; command_line_sha256=$arguments.source_sha256 }
        }
    }))
    $probes.Add((Invoke-SAS94Probe 'service_dependencies' { Get-Service -ErrorAction Stop | Select-Object Name,@{n='RequiredServices';e={@($_.ServicesDependedOn | ForEach-Object { $_.Name })}},@{n='DependentServices';e={@($_.DependentServices | ForEach-Object { $_.Name })}} }))
    $probes.Add((Invoke-SAS94Probe 'processes' { Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object ProcessId,ParentProcessId,Name,ExecutablePath }))
    $probes.Add((Invoke-SAS94Probe 'tcp_listeners' { Get-NetTCPConnection -State Listen -ErrorAction Stop | Select-Object LocalAddress,LocalPort,OwningProcess }))
    $probes.Add((Invoke-SAS94Probe 'udp_endpoints' { Get-NetUDPEndpoint -ErrorAction Stop | Select-Object LocalAddress,LocalPort,OwningProcess }))
    $probes.Add((Invoke-SAS94Probe 'scheduled_tasks' {
        foreach ($task in @(Get-ScheduledTask -ErrorAction Stop | Where-Object { $_.TaskName -match '(?i)SAS|backup' -or $_.TaskPath -match '(?i)SAS' })) {
            $actions=@(foreach ($action in $task.Actions) { [pscustomobject]@{ executable=Get-SAS94SafeValue $action.Execute; working_directory=Get-SAS94SafeValue $action.WorkingDirectory; arguments=(Get-SAS94SafeArguments ('action.exe '+$action.Arguments)) } })
            $info=$null; $infoStatus='collected'
            try { $info=Get-ScheduledTaskInfo -InputObject $task -ErrorAction Stop } catch { $infoStatus=(Get-SAS94Failure $_).status }
            [pscustomobject]@{ name=$task.TaskName; path=$task.TaskPath; state=[string]$task.State; user_id=$task.Principal.UserId; actions=$actions;
                last_run_time=if($info){$info.LastRunTime}else{$null}; last_task_result=if($info){$info.LastTaskResult}else{$null}; next_run_time=if($info){$info.NextRunTime}else{$null}; history_status=$infoStatus }
        }
    }))
    return @($probes.ToArray())
}

function Get-SAS94RegisteredRoots {
    $roots=[Collections.Generic.List[object]]::new(); $events=[Collections.Generic.List[object]]::new()
    foreach ($view in @([Microsoft.Win32.RegistryView]::Registry64,[Microsoft.Win32.RegistryView]::Registry32)) {
        $base=$null
        try {
            $base=[Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,$view)
            foreach ($relative in @('SOFTWARE\SAS Institute Inc.','SOFTWARE\SAS Institute')) {
                $start=$base.OpenSubKey($relative,$false)
                if (-not $start) { continue }
                $queue=[Collections.Generic.Queue[object]]::new(); $queue.Enqueue([pscustomobject]@{key=$start; path=$relative; depth=0})
                $visited=0
                while ($queue.Count -and $visited -lt 300) {
                    $entry=$queue.Dequeue(); $key=$entry.key; $visited++
                    try {
                        foreach ($name in $key.GetValueNames()) {
                            if ($name -notmatch '^(?i)(SASHome|SAS_HOME|InstallLocation|InstallDir|InstallPath|ConfigurationDirectory|ConfigPath)$') { continue }
                            $value=$key.GetValue($name,$null,[Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
                            if ($value -is [string] -and (Get-SAS94SafeValue $value)) {
                                $kind=if($name -match '(?i)config'){'ConfigRoot'}else{'SasHome'}
                                $roots.Add([pscustomobject]@{ kind=$kind; path=$value; evidence='windows_registry'; source=('HKLM/'+$view+'/'+$entry.path+'/'+$name) })
                            }
                        }
                        if ($entry.depth -lt 5) {
                            foreach ($name in $key.GetSubKeyNames()) {
                                try { $child=$key.OpenSubKey($name,$false); if ($child) { $queue.Enqueue([pscustomobject]@{key=$child; path=$entry.path+'\'+$name; depth=$entry.depth+1}) } }
                                catch { $events.Add([pscustomobject]@{ probe='registered_roots'; status=(Get-SAS94Failure $_).status; view=[string]$view }) }
                            }
                        }
                    } finally { $key.Dispose() }
                }
                if ($queue.Count) { $events.Add([pscustomobject]@{probe='registered_roots'; status='truncated'; reason='registry_key_limit'}) }
                while ($queue.Count) { $queue.Dequeue().key.Dispose() }
            }
            $events.Add([pscustomobject]@{ probe='registered_roots'; status='collected'; view=[string]$view })
        }
        catch { $events.Add([pscustomobject]@{ probe='registered_roots'; status=(Get-SAS94Failure $_).status; view=[string]$view }) }
        finally { if ($base) { $base.Dispose() } }
    }
    return [pscustomobject]@{ roots=@($roots.ToArray()); events=@($events.ToArray()) }
}

function Write-SAS94Json {
    param([string]$Path, $Value)
    if ([IO.File]::Exists($Path)) { throw 'Refusing to overwrite an output file.' }
    $json=ConvertTo-Json -InputObject $Value -Depth 16
    [IO.File]::WriteAllText($Path,$json,[Text.UTF8Encoding]::new($false))
}

function Invoke-SAS94Collection {
    [CmdletBinding()]
    param(
        [string]$OutputRoot=(Join-Path ([IO.Path]::GetTempPath()) 'SAS94-collections'),
        [string[]]$SasHome=@(), [string[]]$ConfigRoot=@(), [switch]$SkipWindowsQueries,
        [int]$MaxFiles=3000, [int]$MaxDepth=8, [long]$MaxFileBytes=8388608, [long]$MaxTotalBytes=134217728
    )
    if ($MaxFiles -lt 1 -or $MaxDepth -lt 0 -or $MaxFileBytes -lt 1024 -or $MaxTotalBytes -lt 1024) { throw 'Invalid collection limits.' }
    if (-not $SkipWindowsQueries -and $env:OS -ne 'Windows_NT') { throw 'Windows is required. SkipWindowsQueries is only for bounded offline/fixture inspection.' }
    $outCheck=Test-SAS94LocalPath -Path $OutputRoot -RequireDirectory -AllowMissing
    if (-not $outCheck.allowed) { throw ('OutputRoot rejected: '+$outCheck.reason) }
    $candidates=[Collections.Generic.List[object]]::new()
    foreach ($path in $SasHome) { $candidates.Add([pscustomobject]@{kind='SasHome';path=$path;evidence='operator_parameter';source='SasHome'}) }
    foreach ($path in $ConfigRoot) { $candidates.Add([pscustomobject]@{kind='ConfigRoot';path=$path;evidence='operator_parameter';source='ConfigRoot'}) }
    $events=[Collections.Generic.List[object]]::new()
    $probes=@()
    if ($SkipWindowsQueries) { $events.Add([pscustomobject]@{probe='windows_and_registry';status='skipped';reason='SkipWindowsQueries'}) }
    else {
        $probes=@(Get-SAS94WindowsProbes)
        $registered=Get-SAS94RegisteredRoots
        foreach ($item in $registered.roots) { $candidates.Add($item) }
        foreach ($item in $registered.events) { $events.Add($item) }
        foreach ($probe in $probes | Where-Object { $_.name -eq 'services' }) {
            foreach ($service in $probe.records) {
                if ($service.executable -match '^(?i)(.+?)[\\/]SASFoundation[\\/]') {
                    $candidates.Add([pscustomobject]@{kind='SasHome';path=$matches[1];evidence='registered_service_executable';source=$service.name})
                }
                foreach ($option in $service.allowed_arguments) {
                    if ($option.name -eq 'config' -and $option.value -match '^(?i)(.+?[\\/]Lev\d+)(?:[\\/]|$)') {
                        $candidates.Add([pscustomobject]@{kind='ConfigRoot';path=$matches[1];evidence='registered_service_config_argument';source=$service.name})
                    }
                }
            }
        }
    }
    $roots=[Collections.Generic.List[object]]::new(); $seenRoots=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($candidate in $candidates) {
        $candidateLocation=Test-SAS94LocalPath -Path $candidate.path -RequireDirectory -AllowMissing
        if ($candidateLocation.allowed -and (Test-SAS94WithinPath -Path $outCheck.path -Root $candidateLocation.path)) { throw 'OutputRoot must be outside every requested or discovered source root.' }
        $check=Test-SAS94LocalPath -Path $candidate.path -RequireDirectory
        if (-not $check.allowed) { $events.Add([pscustomobject]@{probe='source_root';status='rejected';path=$candidate.path;reason=$check.reason}); continue }
        if (Test-SAS94WithinPath -Path $outCheck.path -Root $check.path) { throw 'OutputRoot must be outside every source root.' }
        if ($seenRoots.Add($check.path)) { $roots.Add([pscustomobject]@{kind=$candidate.kind;path=$check.path;evidence=$candidate.evidence;source=$candidate.source}) }
    }
    if (-not $roots.Count) { $events.Add([pscustomobject]@{probe='source_roots';status='not_determined';reason='No usable roots; provide explicit SasHome/ConfigRoot paths.'}) }
    [void][IO.Directory]::CreateDirectory($outCheck.path)
    $hostName=[Environment]::MachineName
    $collectionId='SAS94-'+($hostName -replace '[^A-Za-z0-9_.-]','_')+'-'+[DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')+'-'+[Guid]::NewGuid().ToString('N').Substring(0,8)
    $output=Join-Path $outCheck.path $collectionId
    if (Test-Path -LiteralPath $output) { throw 'Collection output already exists.' }
    [void][IO.Directory]::CreateDirectory($output)
    $started=[DateTime]::UtcNow.ToString('o')
    $files=[Collections.Generic.List[object]]::new(); $settings=[Collections.Generic.List[object]]::new(); $relations=[Collections.Generic.List[object]]::new(); $registries=[Collections.Generic.List[object]]::new()
    $seenFiles=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $queue=[Collections.Generic.Queue[object]]::new()
    $seenDirectories=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    # Deployment registries and selected configuration roots precede broad
    # SASHome traversal, so binary/JAR trees cannot consume their file budget.
    foreach ($root in $roots | Where-Object {$_.kind -eq 'ConfigRoot'}) { $queue.Enqueue([pscustomobject]@{path=$root.path;depth=0;root=$root}) }
    foreach ($root in $roots | Where-Object {$_.kind -eq 'SasHome'}) {
        foreach ($relative in @('deploymntreg','SASDeploymentRegistry','SASFoundation/9.4')) {
            $priority=Join-Path $root.path $relative
            $priorityCheck=Test-SAS94LocalPath -Path $priority -RequireDirectory
            $priorityDepth=@($relative -split '[\\/]').Count
            if ($priorityCheck.allowed -and $priorityDepth -le $MaxDepth) { $queue.Enqueue([pscustomobject]@{path=$priorityCheck.path;depth=$priorityDepth;root=$root}) }
        }
    }
    foreach ($root in $roots) { $queue.Enqueue([pscustomobject]@{path=$root.path;depth=0;root=$root}) }
    $visitedFiles=0; $visitedDirectories=0; $bytesRead=[long]0; $limited=$false
    while ($queue.Count -gt 0 -and -not $limited) {
        $entry=$queue.Dequeue(); $directoryCheck=Test-SAS94LocalPath -Path $entry.path -RequireDirectory
        if (-not $directoryCheck.allowed) { $events.Add([pscustomobject]@{probe='directory';path=$entry.path;status='rejected';reason=$directoryCheck.reason}); continue }
        if (-not $seenDirectories.Add($directoryCheck.path)) { continue }
        $visitedDirectories++
        if ($visitedDirectories -gt $MaxFiles) { $events.Add([pscustomobject]@{probe='file_scan';status='truncated';reason='directory_limit'}); break }
        $enumerator=$null
        try {
            $enumerator=([IO.DirectoryInfo]::new($entry.path)).EnumerateFileSystemInfos().GetEnumerator()
            while ($enumerator.MoveNext()) {
                $item=$enumerator.Current
                if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { $events.Add([pscustomobject]@{probe='file_scan';path=$item.FullName;status='rejected';reason='reparse_or_symbolic_link'}); continue }
                if (($item.Attributes -band [IO.FileAttributes]::Directory) -ne 0) {
                    if ($entry.depth -lt $MaxDepth) { $queue.Enqueue([pscustomobject]@{path=$item.FullName;depth=$entry.depth+1;root=$entry.root}) }
                    else { $events.Add([pscustomobject]@{probe='file_scan';path=$item.FullName;status='truncated';reason='depth_limit'}) }
                    continue
                }
                if (-not $seenFiles.Add($item.FullName)) { continue }
                $visitedFiles++
                if ($visitedFiles -gt $MaxFiles) { $events.Add([pscustomobject]@{probe='file_scan';status='truncated';reason='file_limit'}); $limited=$true; break }
                $extension=$item.Extension.ToLowerInvariant()
                if ($item.Name -ieq 'Instructions.html' -or $extension -notin @('.cfg','.ini','.properties','.xml','.sas','.response','.bat','.cmd','.ps1','.log')) { continue }
                $record=[ordered]@{source_id=('file-'+$files.Count);path=$item.FullName;root=$entry.root.path;bytes=$item.Length;last_write_utc=$item.LastWriteTimeUtc.ToString('o');collection_host=$hostName;sha256=$null;status='metadata_only';omitted_settings=0}
                if ($extension -in @('.log','.bat','.cmd','.ps1')) { $record.status='metadata_only_not_copied'; $files.Add([pscustomobject]$record); continue }
                if ($item.Length -gt $MaxFileBytes) { $record.status='file_size_limit'; $files.Add([pscustomobject]$record); continue }
                if ($bytesRead+$item.Length -gt $MaxTotalBytes) { $record.status='total_bytes_limit'; $files.Add([pscustomobject]$record); $events.Add([pscustomobject]@{probe='file_scan';status='truncated';reason='total_bytes_limit'}); $limited=$true; break }
                try {
                    $readCount=[long]0
                    try { $bytes=Read-SAS94SafeBytes -Path $item.FullName -Limit ([Math]::Min($MaxFileBytes,$MaxTotalBytes-$bytesRead)) -ReadCount ([ref]$readCount) }
                    finally { $bytesRead+=$readCount }
                    $record.sha256=Get-SAS94Hash $bytes
                    $after=Get-Item -LiteralPath $item.FullName -Force -ErrorAction Stop
                    if ($after.Length -ne $item.Length -or $after.LastWriteTimeUtc -ne $item.LastWriteTimeUtc) { $record.status='changed_during_read'; $files.Add([pscustomobject]$record); continue }
                    if ($extension -eq '.xml' -and ($item.Name -ieq 'registry.xml' -or $item.Name -match '^registry_.*\.xml$')) {
                        $data=Get-SAS94DeploymentRegistry -Path $item.FullName -SourceId $record.source_id -Bytes $bytes
                        $registries.Add($data); $record.status='deployment_registry_parsed'
                    }
                    else {
                        $data=Get-SAS94Configuration -Path $item.FullName -SourceId $record.source_id -Bytes $bytes
                        foreach ($setting in $data.records) { $settings.Add($setting) }
                        foreach ($relation in $data.references) { $relations.Add($relation) }
                        $record.omitted_settings=$data.omitted_settings; $record.status='allowlisted_configuration_parsed'
                    }
                }
                catch { $failure=Get-SAS94Failure $_; $record.status=$failure.status; $record.error_type=$failure.error_type }
                $files.Add([pscustomobject]$record)
            }
        }
        catch { $failure=Get-SAS94Failure $_; $events.Add([pscustomobject]@{probe='directory';path=$entry.path;status=$failure.status;error_type=$failure.error_type}) }
        finally { if ($enumerator -is [IDisposable]) { $enumerator.Dispose() } }
    }
    $identity=[ordered]@{collection_id=$collectionId;collector_version='1.0';schema='sas94-host-collection-v1';hostname=$hostName;collected_utc=$started;platform=[Environment]::OSVersion.Platform.ToString();powershell_version=$PSVersionTable.PSVersion.ToString();windows_queries_skipped=[bool]$SkipWindowsQueries}
    $payloads=[ordered]@{
        'host.json'=$identity;
        'probes.json'=@($probes);
        'roots.json'=@($roots.ToArray());
        'files.json'=@($files.ToArray());
        'configuration.json'=[ordered]@{settings=@($settings.ToArray());references=@($relations.ToArray());policy='Only literal references are collected; SAS code/macros/includes are never executed. Shared paths do not imply one product owner.'};
        'deployment-registry.json'=@($registries.ToArray());
        'services.json'=@($probes | Where-Object {$_.name -eq 'services'} | ForEach-Object {$_.records});
        'processes.json'=@($probes | Where-Object {$_.name -eq 'processes'} | ForEach-Object {$_.records});
        'listeners.json'=@($probes | Where-Object {$_.name -in @('tcp_listeners','udp_endpoints')});
        'events.json'=@($events.ToArray())
    }
    $partial=@($probes | Where-Object {$_.status -ne 'collected'}).Count -gt 0 -or
        @($probes | Where-Object {$_.name -eq 'scheduled_tasks'} | ForEach-Object {$_.records} | Where-Object {$_.history_status -ne 'collected'}).Count -gt 0 -or
        @($events | Where-Object {$_.status -notin @('collected','skipped')}).Count -gt 0 -or
        @($files | Where-Object {$_.status -notin @('metadata_only_not_copied','deployment_registry_parsed','allowlisted_configuration_parsed')}).Count -gt 0
    $status=[ordered]@{status=if($partial){'partial'}elseif($SkipWindowsQueries){'offline_files_only'}else{'collected'};collection_id=$collectionId;completed_utc=[DateTime]::UtcNow.ToString('o');visited_files=$visitedFiles;visited_directories=$visitedDirectories;bytes_read=$bytesRead;source_files=$files.Count;
        limits=[ordered]@{max_files=$MaxFiles;max_depth=$MaxDepth;max_file_bytes=$MaxFileBytes;max_total_bytes=$MaxTotalBytes};
        limitations=@('Collection reflects observed current host/files and access scope, not historical installation success.', 'Windows VM inventory describes guest resources, not necessarily physical hardware.', 'Arbitrary arguments, unknown properties and raw configuration/log files are omitted.', 'SAS metadata/runtime collectors must be executed separately with suitable SAS access.', 'A copied registry file is not proof of its historical machine of origin.', 'Missing, denied and truncated probes do not prove absence.', 'No restore, service restart, installer, Instructions.html, or active connection test was run.')}
    $payloads['status.json']=$status
    foreach ($name in $payloads.Keys) { Write-SAS94Json -Path (Join-Path $output $name) -Value $payloads[$name] }
    $outputs=@(Get-ChildItem -LiteralPath $output -File | ForEach-Object { [pscustomobject]@{name=$_.Name;bytes=$_.Length;sha256=Get-SAS94Hash ([IO.File]::ReadAllBytes($_.FullName))} })
    Write-SAS94Json -Path (Join-Path $output 'manifest.json') -Value ([ordered]@{collection_id=$collectionId;hostname=$hostName;collected_utc=$started;outputs=$outputs;source_manifest='files.json';source_files_not_copied=$true})
    $sums=@(Get-ChildItem -LiteralPath $output -File | ForEach-Object { (Get-SAS94Hash ([IO.File]::ReadAllBytes($_.FullName)))+'  '+$_.Name })
    [IO.File]::WriteAllLines((Join-Path $output 'SHA256SUMS'),$sums,[Text.UTF8Encoding]::new($false))
    return [pscustomobject]@{OutputDirectory=$output;Status=$status.status;SourceFiles=$files.Count;WindowsQueriesSkipped=[bool]$SkipWindowsQueries}
}

if ($MyInvocation.InvocationName -ne '.') {
    Invoke-SAS94Collection -OutputRoot $OutputRoot -SasHome $SasHome -ConfigRoot $ConfigRoot -SkipWindowsQueries:$SkipWindowsQueries -MaxFiles $MaxFiles -MaxDepth $MaxDepth -MaxFileBytes $MaxFileBytes -MaxTotalBytes $MaxTotalBytes
}
