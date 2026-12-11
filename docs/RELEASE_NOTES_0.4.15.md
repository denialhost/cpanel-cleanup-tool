# CCT v0.4.15 · Detección de actualizaciones

## Cambio
- El panel WHM vuelve a detectar versiones nuevas aunque en GitHub estén marcadas como prerelease. Antes consultaba `/releases/latest`, que ignora prereleases y respondía 404.

## Actualizar
```bash
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/denialhost/cpanel-cleanup-tool/releases/download/v0.4.15/install-cct.sh -o /root/install-cct.sh
bash /root/install-cct.sh 0.4.15
```
