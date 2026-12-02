
param([Parameter(Mandatory)][string]$Manifest)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$jobs = Get-Content -LiteralPath $Manifest -Raw -Encoding UTF8 | ConvertFrom-Json
$results = foreach ($job in $jobs) {
    $source = [Drawing.Image]::FromFile($job.source)
    try {
        if ($job.kind -eq 'gif') {
            $frames = [Drawing.Imaging.FrameDimension]::Time
            $frame = [int][Math]::Floor(($source.GetFrameCount($frames) - 1) / 2)
            $null = $source.SelectActiveFrame($frames, $frame)
        }
        if ($job.crop) {
            $left, $top, $right, $bottom = $job.crop
            if ($source.Width -ne $job.size[0] -or $source.Height -ne $job.size[1]) {
                throw "Image dimensions differ from crop metadata: $($job.source)"
            }
            $rect = [Drawing.Rectangle]::FromLTRB($left, $top, $right, $bottom)
        } else {
            $rect = [Drawing.Rectangle]::new(0, 0, $source.Width, $source.Height)
        }
        $scale = [Math]::Min(1.0, $job.max / [Math]::Max($rect.Width, $rect.Height))
        $width = [Math]::Max(1, [int]($rect.Width * $scale))
        $height = [Math]::Max(1, [int]($rect.Height * $scale))
        $bitmap = [Drawing.Bitmap]::new($width, $height)
        try {
            $graphics = [Drawing.Graphics]::FromImage($bitmap)
            try {
                $graphics.Clear([Drawing.Color]::White)
                $graphics.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
                $dest = [Drawing.Rectangle]::new(0, 0, $width, $height)
                $graphics.DrawImage($source, $dest, $rect, [Drawing.GraphicsUnit]::Pixel)
            } finally { $graphics.Dispose() }
            $bitmap.Save($job.destination, [Drawing.Imaging.ImageFormat]::Jpeg)
        } finally { $bitmap.Dispose() }
        [pscustomobject]@{ key = $job.key; width = $width; height = $height }
    } finally { $source.Dispose() }
}
ConvertTo-Json -InputObject @($results) -Compress
