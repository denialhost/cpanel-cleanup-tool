# CCT v0.4.11 · Desglose de espacio sin DiskUsage

## Que corrige
- Si cPanel no entrega `DiskUsage` (cuentas suspendidas, caché rota), el plugin estima correo/web/respaldos/logs con `du` sobre el home y colorea la barra.
- Las bases de datos (fuera del home) pueden figurar en **Otros** en ese modo.

## Actualizar
```bash
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/denialhost/cpanel-cleanup-tool/releases/download/v0.4.11/install-cct.sh -o /root/install-cct.sh
bash /root/install-cct.sh 0.4.11
```
