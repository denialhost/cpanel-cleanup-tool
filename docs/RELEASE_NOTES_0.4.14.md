# CCT v0.4.14 · Cabecera WHM Jupiter

## Cambio
- El wrapper WHM declara `theme=jupiter` para que la barra nativa (stats, búsqueda, iconos) cargue sus estilos. Sin eso el tema caía en `legacy` y la cabecera se veía rota solo en CCT.

## Actualizar
```bash
curl --proto '=https' --tlsv1.2 -fsSL https://github.com/denialhost/cpanel-cleanup-tool/releases/download/v0.4.14/install-cct.sh -o /root/install-cct.sh
bash /root/install-cct.sh 0.4.14
```
