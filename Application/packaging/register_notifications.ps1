# Opcional. Registra o AppUserModelID "ThumbnailAI" só para o usuário atual (HKCU), para a notificação
# do Windows mostrar "Thumbnail AI" em vez de "Windows PowerShell". Para desfazer, apague a chave abaixo.
$key = 'HKCU:\Software\Classes\AppUserModelId\ThumbnailAI'
New-Item -Path $key -Force | Out-Null
New-ItemProperty -Path $key -Name DisplayName -Value 'Thumbnail AI' -PropertyType String -Force | Out-Null
$icon = Join-Path $PSScriptRoot 'icon.png'
if (Test-Path $icon) { New-ItemProperty -Path $key -Name IconUri -Value $icon -PropertyType String -Force | Out-Null }
Write-Host "Registrado: $key"
