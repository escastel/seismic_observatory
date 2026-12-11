# V1 · Diagnóstico de las profundidades negativas sin marca

**Fecha**: 2026-12-11 · **Datos**: instantánea pública del 2026-12-02 22:35 UTC (`data/snapshots/20261202-2235/`, 35.294 eventos reales, versión 1), la misma de la que salen los mockups. No se consultó la base en uso.

**Esperado** (hallazgo del mockup de Calidad del dato): 36 eventos con profundidad negativa y 31 con la marca `negative_depth`.

**Orden**:

```text
py -X utf8 docs/evidence/019/check_negative_depth.py data/snapshots/20261202-2235/dashboard-snapshot.tar.gz
```

**Observado**:

```text
Eventos reales con profundidad negativa: 36
usgs_feed · con marca · después de la regla: 31
usgs_feed · sin marca · antes de la regla: 5
Sin marca:
  ci41362271 usgs_feed M1.17 -0.8 km ingerido 2026-11-15 00:47:29.670922+00
  uu80164581 usgs_feed M2.15 -0.119999997317791 km ingerido 2026-11-15 00:47:31.290474+00
  hv75070747 usgs_feed M1.94 -2.74000000953674 km ingerido 2026-11-15 18:41:50.770135+00
  uw714139391 usgs_feed M0.75 -0.8 km ingerido 2026-11-16 07:53:30.110236+00
  nc75466932 usgs_feed M1.83 -0.689999997615814 km ingerido 2026-11-16 07:53:30.415692+00
```

**Causa**: la regla `negative_depth` entró en el consumidor en el commit `25ca613` (spec 004) el 2026-11-16 a las 08:18:56 UTC. Los 5 eventos sin marca se escribieron antes con el consumidor de la spec 003, que no calculaba marcas, y no han recibido después ninguna versión con `updated` posterior, así que su estado actual no se ha recalculado (principio II). Los 31 marcados se ingirieron todos después. La regla es correcta; faltaba reaplicar las reglas a las filas antiguas, que es lo que hace `quality-reflag` (V2, V3; en la base en uso, V13).

En la instantánea ningún evento del catálogo tiene profundidad negativa: los 36 son del feed (los 5 sin marca, de magnitud < 2,5).

**Resultado**: superado para la instantánea. Falta repetir la consulta `negative-depth-diagnosis` sobre una base (local en T004; la base en uso en V13).
