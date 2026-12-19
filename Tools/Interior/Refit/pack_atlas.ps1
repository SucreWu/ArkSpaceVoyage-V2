param([Parameter(Mandatory)][string]$Source,[Parameter(Mandatory)][string]$Output)
$ErrorActionPreference='Stop'
$null=New-Item -ItemType Directory -Path $Output -Force
# ArmorPaint 当前构建最低画布为 2048。四个子样本合成一个 1K 像素，颜色在线性空间平均，法线重新归一。
if (!('ArkAtlasFilter' -as [type])) {
Add-Type -TypeDefinition @"
using System;
public static class ArkAtlasFilter
{
    static byte Encode(double a)
    {
        return (byte)Math.Clamp((int)Math.Round(a * 255.0), 0, 255);
    }
    public static byte[] Pack(byte[] pixels, string layer)
    {
        const int n = 1024;
        var result = new byte[n * n * 4];
        var lut = new double[256];
        for (int i = 0; i < 256; i++)
        {
            double t = i / 255.0;
            lut[i] = layer == "base" ? (t <= 0.04045 ? t/12.92 : Math.Pow((t + .055) / 1.055, 2.4)) : t;
        }
        var v = new double[3];
        for (int y = 0; y < n; y++)
        {
            for (int x = 0; x < n; x++)
            {
                int src = (y * n * 4 + x * 2) * 4;
                int dst = (y * n + x) * 4;
                for (int i = 0; i < 3; i++)
                {
                    int p = src + i;
                    double a = .25 * (lut[pixels[p]] + lut[pixels[p+4]] + lut[pixels[p+8*n]] + lut[pixels[p+8*n+4]]);
                    if (layer == "base") a = a <= .0031308 ? 12.92 * a : 1.055 * Math.Pow(a, 1.0/2.4) - .055;
                    v[i] = layer=="nor" ? a * 2 - 1 : a;
                }
                if (layer=="nor")
                {
                    double f = .5 / Math.Max(.001,Math.Sqrt(v[0]*v[0]+v[1]*v[1]+v[2]*v[2]));
                    for (int i = 0; i < 3; i++) v[i] = .5 + f * v[i];
                }
                for (int i = 0; i < 3; i++) result[dst+i] = Encode(v[i]);
                result[dst+3] = 255;
            }
        }
        return result;
    }
}
"@
}
$format=[Drawing.Imaging.PixelFormat]::Format32bppArgb
foreach ($layer in 'base','nor','orm') {
    $sourceFile=Join-Path $Source "Hydro_$layer.png"
    $image=[Drawing.Bitmap]::new($sourceFile)
    $small=[Drawing.Bitmap]::new(1024,1024,$format)
    try {
        if ($image.Width -ne 2048 -or $image.Height -ne 2048) { throw "请输入 2K 的 ArmorPaint 烘焙通道" }
        $lock=$image.LockBits([Drawing.Rectangle]::new(0,0,2048,2048),[Drawing.Imaging.ImageLockMode]::ReadOnly,$format)
        if($lock.Stride -ne 8192) {throw "源像素行格式有变"}
        $pixels=[byte[]]::new(2048*2048*4)
        [Runtime.InteropServices.Marshal]::Copy($lock.Scan0,$pixels,0,$pixels.Length)
        $image.UnlockBits($lock)
        $outputData=[ArkAtlasFilter]::Pack($pixels,$layer)
        $local=$small.LockBits([Drawing.Rectangle]::new(0,0,1024,1024),[Drawing.Imaging.ImageLockMode]::WriteOnly,$format)
        [Runtime.InteropServices.Marshal]::Copy($outputData,0,$local.Scan0,$outputData.Length)
        $small.UnlockBits($local)
        $name=@{base='BaseColor';nor='Normal';orm='ORM'}[$layer]
        $small.Save((Join-Path $Output "T_Hydro$name.png"),[Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $image.Dispose()
        $small.Dispose()
    }
}
Get-ChildItem -LiteralPath $Output -Filter "T_Hydro*.png" | Select-Object Name,Length
