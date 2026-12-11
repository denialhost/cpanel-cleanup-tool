# CCT v0.4.12 · Actualización desde WHM

## Novedades
- El panel WHM comprueba la última release en GitHub y ofrece **Actualizar ahora**.
- Descarga el instalador público, verifica SHA-256 y ejecuta la misma ruta que `install-cct.sh` (solo root).

## Actualizar
```bash
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/denialhost/cpanel-cleanup-tool/releases/download/v0.4.12/install-cct.sh -o /root/install-cct.sh
bash /root/install-cct.sh 0.4.12
```
