Add-Type -AssemblyName System.Drawing
$rows = Import-Csv (Join-Path $PSScriptRoot 'output\response.csv')
$bmp = [System.Drawing.Bitmap]::new(1200, 780)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$g.Clear([System.Drawing.Color]::White)
$font = [System.Drawing.Font]::new('Arial', 12)
$small = [System.Drawing.Font]::new('Arial', 10)
$title = [System.Drawing.Font]::new('Arial', 16, [System.Drawing.FontStyle]::Bold)
$black = [System.Drawing.Brushes]::Black
$grid = [System.Drawing.Pen]::new([System.Drawing.Color]::LightGray, 1)
$blue = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(26,65,136), 2)
$red = [System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(175,77,43), 2)
$red.DashStyle = [System.Drawing.Drawing2D.DashStyle]::Dash
$g.DrawString('Straight wire: simulated transmission and reflection', $title, $black, 60, 16)
$g.DrawString('1 m copper wire; radius 1 mm; height 20 mm; 50 ohm ports; 100 electrical sections', $small, $black, 60, 50)
$panels = @(@{key='s21'; ref='reference_s21'; top=100; min=-12; max=1; label='S21 magnitude (dB)'}, @{key='s11'; ref='reference_s11'; top=395; min=-80; max=0; label='S11 magnitude (dB)'})
foreach ($p in $panels) {
    $left=100; $right=1130; $top=$p.top; $bottom=$top+230
    $g.DrawString($p.label, $font, $black, $left, ($top-25))
    for ($i=0; $i -le 4; $i++) {
        $y=$top+$i*($bottom-$top)/4
        $value=$p.max-$i*($p.max-$p.min)/4
        $g.DrawLine($grid, [single]$left, [single]$y, [single]$right, [single]$y)
        $g.DrawString(('{0:0.0}' -f $value), $small, $black, 45, [single]($y-7))
    }
    for ($i=0; $i -le 3; $i++) {
        $x=$left+$i*($right-$left)/3
        $g.DrawLine($grid, [single]$x, [single]$top, [single]$x, [single]$bottom)
        $g.DrawString(('1e{0}' -f (5+$i)), $small, $black, [single]($x-12), [single]($bottom+6))
    }
    $g.DrawRectangle([System.Drawing.Pens]::Black, $left, $top, ($right-$left), ($bottom-$top))
    foreach ($series in @(@{key=$p.ref; pen=$red}, @{key=$p.key; pen=$blue})) {
        $previous=$null
        foreach ($row in $rows) {
            $f=[double]$row.frequency_hz
            $re=[double]$row.($series.key + '_real'); $im=[double]$row.($series.key + '_imag')
            $mag=[math]::Max(1e-14,[math]::Sqrt($re*$re+$im*$im))
            $db=20*[math]::Log10($mag)
            $x=$left+([math]::Log10($f)-5)/3*($right-$left)
            $y=$top+($p.max-$db)/($p.max-$p.min)*($bottom-$top)
            $y=[math]::Min($bottom,[math]::Max($top,$y))
            if ($null -ne $previous) { $g.DrawLine($series.pen, [single]$previous.x, [single]$previous.y, [single]$x, [single]$y) }
            $previous=@{x=$x;y=$y}
        }
    }
    $g.DrawString('Frequency (Hz)', $small, $black, 550, [single]($bottom+26))
}
$g.DrawLine($blue, 68, 735, 110, 735); $g.DrawString('ngspice', $small, $black, 118, 727)
$g.DrawLine($red, 260, 735, 302, 735); $g.DrawString('analytical reference (overlaps simulation)', $small, $black, 310, 727)
$file=Join-Path $PSScriptRoot 'output\straight-response.png'
$bmp.Save($file, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose(); $font.Dispose(); $small.Dispose(); $title.Dispose(); $grid.Dispose(); $blue.Dispose(); $red.Dispose()
Write-Output $file
