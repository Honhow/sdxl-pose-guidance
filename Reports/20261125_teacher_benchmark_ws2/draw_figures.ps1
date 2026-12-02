param([Parameter(Mandatory=$true)][string]$Manifest)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$data = Get-Content -LiteralPath $Manifest -Encoding UTF8 -Raw | ConvertFrom-Json
$output = Split-Path -Parent $Manifest
$white = [System.Drawing.Brushes]::White
$ink = [System.Drawing.Brushes]::Black
$axis = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(65, 78, 90)), 1.5
$grid = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(224, 231, 235)), 1
$threshold = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(117, 126, 139)), 1.6
$threshold.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$arm = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(184, 13, 113, 103))
$leg = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(192, 168, 82, 21))
$text = New-Object System.Drawing.Font 'Microsoft YaHei UI', 13
$ticks = New-Object System.Drawing.Font 'Microsoft YaHei UI', 11
$center = New-Object System.Drawing.StringFormat
$center.Alignment = [System.Drawing.StringAlignment]::Center
$center.LineAlignment = [System.Drawing.StringAlignment]::Center
$xMax = [math]::Ceiling(($data.points | Measure-Object -Property gap -Maximum).Maximum / 30) * 30
$yMax = [math]::Ceiling(($data.points | Measure-Object -Property error -Maximum).Maximum / 30) * 30
$left = 104
$right = 960
$top = 60
$bottom = 480
$degree = [string][char]176

foreach ($lang in 'zh','en','de') {
    $bmp = New-Object System.Drawing.Bitmap 1000, 550
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    try {
        $g.Clear([System.Drawing.Color]::White)
        $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        for ($value = 0; $value -le $xMax; $value += 30) {
            [single]$x = $left + ($right - $left) * $value / $xMax
            $g.DrawLine($grid, $x, [single]$top, $x, [single]$bottom)
            $g.DrawString("$value$degree", $ticks, $ink, $x, [single]($bottom + 16), $center)
        }
        for ($value = 0; $value -le $yMax; $value += 30) {
            [single]$y = $bottom - ($bottom - $top) * $value / $yMax
            $g.DrawLine($grid, [single]$left, $y, [single]$right, $y)
            $g.DrawString("$value$degree", $ticks, $ink, [single]($left - 26), $y, $center)
        }
        [single]$gapThreshold = $left + ($right - $left) * 15 / $xMax
        [single]$errorThreshold = $bottom - ($bottom - $top) * 45 / $yMax
        $g.DrawLine($threshold, $gapThreshold, [single]$top, $gapThreshold, [single]$bottom)
        $g.DrawLine($threshold, [single]$left, $errorThreshold, [single]$right, $errorThreshold)
        foreach ($point in $data.points) {
            $brush = if ($point.limb -eq 'arm') { $arm } else { $leg }
            [single]$x = $left + ($right - $left) * $point.gap / $xMax
            [single]$y = $bottom - ($bottom - $top) * $point.error / $yMax
            $g.FillEllipse($brush, [single]($x - 4.6), [single]($y - 4.6), [single]9.2, [single]9.2)
        }
        $g.DrawLine($axis, $left, $top, $left, $bottom)
        $g.DrawLine($axis, $left, $bottom, $right, $bottom)
        $g.FillEllipse($arm, 105, 23, 11, 11)
        $g.DrawString($data.labels.arms.$lang, $text, $ink, [single]122, [single]17)
        $g.FillEllipse($leg, 255, 23, 11, 11)
        $g.DrawString($data.labels.legs.$lang, $text, $ink, [single]272, [single]17)
        $g.DrawString($data.labels.x.$lang, $text, $ink, [single](($left + $right) / 2), [single]528, $center)
        $g.TranslateTransform(23, ($top + $bottom) / 2)
        $g.RotateTransform(-90)
        $g.DrawString($data.labels.y.$lang, $text, $ink, [single]0, [single]0, $center)
        $g.ResetTransform()
        $bmp.Save((Join-Path $output "seed-agreement-$lang.png"), [System.Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $g.Dispose()
        $bmp.Dispose()
    }
}

$tile = 330
$header = 32
$bmp = New-Object System.Drawing.Bitmap ($tile * 3), ($tile + $header)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$rgb = [System.Drawing.Image]::FromFile($data.review.input)
$mask = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(245, 114, 123)), 1.5
$leftColor = [System.Drawing.Color]::FromArgb(91, 239, 209)
$rightColor = [System.Drawing.Color]::FromArgb(255, 184, 95)
$titles = @('COCO', 'HuMR #4', 'HuMR #4   L/R')
try {
    $g.Clear([System.Drawing.Color]::FromArgb(24, 37, 50))
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $scale = $tile / 1024.0
    $x0, $y0, $x1, $y1 = $data.review.box
    for ($i = 0; $i -lt $titles.Count; $i++) {
        $offset = $i * $tile
        $g.DrawString($titles[$i], $text, $white, [single]($offset + $tile / 2), [single]($header / 2), $center)
        $g.DrawImage($rgb, $offset, $header, $tile, $tile)
        $g.DrawRectangle($mask, [single]($offset + $x0 * $scale), [single]($header + $y0 * $scale),
            [single](($x1 - $x0) * $scale), [single](($y1 - $y0) * $scale))
        for ($side = 0; $side -lt 2; $side++) {
            $chain = $data.review.panels[$i][$side]
            $color = if ($side -eq 0) { $leftColor } else { $rightColor }
            $pen = New-Object System.Drawing.Pen $color, 3
            $dot = New-Object System.Drawing.SolidBrush $color
            try {
                $coords = foreach ($point in $chain) {
                    New-Object System.Drawing.PointF ([single]($offset + $point[0] * $scale)), ([single]($header + $point[1] * $scale))
                }
                $g.DrawLines($pen, [System.Drawing.PointF[]]$coords)
                foreach ($point in $coords) {
                    $g.FillEllipse($dot, [single]($point.X - 3), [single]($point.Y - 3), [single]6, [single]6)
                }
            } finally {
                $pen.Dispose()
                $dot.Dispose()
            }
        }
    }
    $bmp.Save((Join-Path $output 'case-011-swap.png'), [System.Drawing.Imaging.ImageFormat]::Png)
} finally {
    foreach ($resource in @($rgb, $g, $bmp, $mask, $axis, $grid, $threshold, $arm, $leg, $text, $ticks, $center)) {
        $resource.Dispose()
    }
}
