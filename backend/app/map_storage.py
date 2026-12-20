"""Server-managed revision bundles; request data never becomes a filesystem path.

The database is authoritative. Bundles are prepared atomically before success is
returned; an interrupted transaction can leave an unreferenced bundle, never an
acknowledged map with missing storage. Runtime PNG cache remains compatible with
existing manager image routes.
"""
import io, json, os, tempfile, zipfile
from pathlib import Path
from .db import RUNTIME, uid

FILES=('occupancy.pgm','metadata.yaml','stations.json','checkpoints.json','restricted-zones.json','revision.json','mapping-session.json')

def root():
    path=Path(os.environ.get('REINSPECT_MAP_STORAGE',str(RUNTIME/'map-storage'))).expanduser().resolve()
    path.mkdir(parents=True,exist_ok=True)
    return path

def export_pair(m):
    """Canonical lossless trinary export of validated grid, including unknowns."""
    g=m.geometry
    pgm=f"P5\n{g['width']} {g['height']}\n255\n".encode()+bytes({0:255,100:0,-1:127}[c] for c in g['cells'])
    yaml=(f"image: occupancy.pgm\nresolution: {g['resolution']}\norigin: {json.dumps(g['origin'])}\nnegate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\nmode: trinary\n").encode()
    return pgm,yaml

def entries(m,session=None):
    pgm,yaml=export_pair(m)
    def encoded(value):return json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False).encode()
    return {'occupancy.pgm':pgm,'metadata.yaml':yaml,
        'stations.json':encoded([p for p in m.points if p['type']=='station']),
        'checkpoints.json':encoded([p for p in m.points if p['type']=='checkpoint']),
        # No restricted polygons are invented. Existing unrelated legacy zones are not silently relabelled.
        'restricted-zones.json':encoded(m.geometry.get('restricted_zones',[])),
        'revision.json':encoded({'id':m.id,'property_id':m.property_id,'floor_id':m.floor_id,'map_id':m.map_id,'map_revision':m.map_revision,'record_revision':m.revision,'name':m.name,'description':m.description,'status':m.status,'source_version_id':m.source_version_id,'origin':m.geometry['origin'],'resolution':m.geometry['resolution'],'width':m.geometry['width'],'height':m.geometry['height'],'annotations':m.geometry.get('annotations',[])}),
        'mapping-session.json':encoded(session or {'source':'not_configured','session_data':None})}

def persist(m):
    """An immutable bundle per map ID and optimistic record revision."""
    destination=root()/m.id/str(m.revision)
    if destination.exists():
        # A prior failed database transaction can reuse the same revision number.
        # Verify content rather than overwrite it or claim the wrong revision persisted.
        expected=entries(m)
        if all((destination/name).is_file() and (destination/name).read_bytes()==value for name,value in expected.items()):return
        raise OSError('A conflicting storage revision exists; reload and save as a new revision')
    destination.parent.mkdir(parents=True,exist_ok=True)
    temporary=Path(tempfile.mkdtemp(prefix='.pending-',dir=destination.parent))
    try:
        for name,value in entries(m).items():
            with (temporary/name).open('xb') as stream:stream.write(value);stream.flush();os.fsync(stream.fileno())
        temporary.rename(destination)
    finally:
        if temporary.exists():
            for item in temporary.iterdir():item.unlink()
            temporary.rmdir()

def archive_bytes(m):
    result=io.BytesIO()
    with zipfile.ZipFile(result,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for name,value in entries(m).items():archive.writestr(name,value)
    return result.getvalue()
