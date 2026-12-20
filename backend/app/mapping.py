"""Strict offline ROS trinary PGM/YAML import and cell geometry; no hardware I/O."""
import io, math, re
from pathlib import PurePosixPath
import yaml
from PIL import Image
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_CELLS = 1_000_000
MAX_METADATA_BYTES = 16 * 1024

class MapFormatError(ValueError): pass

class UniqueSafeLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent): raise MapFormatError('YAML aliases are unsupported')
        return super().compose_node(parent, index)
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=deep) for k, _ in node.value]
        if any(not isinstance(k, str) for k in keys) or len(set(keys)) != len(keys):
            raise MapFormatError('Metadata keys must be unique text')
        return super().construct_mapping(node, deep=deep)

def number(value):
    try:
        if type(value) not in (int, float) or not math.isfinite(value): raise MapFormatError('Use finite numeric metadata')
        return float(value)
    except OverflowError as exc: raise MapFormatError('Metadata number exceeds supported finite range') from exc

def parse_metadata(raw, image_name):
    if len(raw) > MAX_METADATA_BYTES: raise MapFormatError('Metadata exceeds 16 KB')
    try: values = yaml.load(raw.decode('utf-8'), Loader=UniqueSafeLoader)
    except (ValueError, UnicodeError, yaml.YAMLError, RecursionError) as exc: raise MapFormatError('Invalid plain ROS map YAML') from exc
    if not isinstance(values, dict): raise MapFormatError('Metadata must be a mapping')
    allowed = {'image', 'resolution', 'origin', 'negate', 'occupied_thresh', 'free_thresh', 'mode', 'width', 'height'}
    if set(values) - allowed: raise MapFormatError('Unsupported metadata field')
    if not {'image', 'resolution', 'origin', 'negate', 'occupied_thresh', 'free_thresh'} <= set(values): raise MapFormatError('ROS map metadata fields are missing')
    ref = values['image']
    # Deliberately never read or resolve this reference. The supplied upload is the only image.
    if not isinstance(ref, str) or not ref or '\\' in ref or '/' in ref or ref in ('.', '..') or ref != image_name:
        raise MapFormatError('YAML image must exactly name the supplied PGM, without a path')
    if values.get('mode', 'trinary') != 'trinary': raise MapFormatError('Only trinary occupancy maps are supported')
    resolution = number(values['resolution'])
    origin = values['origin']
    if resolution <= 0 or resolution > 100 or not isinstance(origin, list) or len(origin) != 3: raise MapFormatError('Invalid map resolution or origin')
    origin = [number(v) for v in origin]
    negate = values['negate']
    if type(negate) != int or negate not in (0, 1): raise MapFormatError('Negate must be integer 0 or 1')
    free, occupied = number(values['free_thresh']), number(values['occupied_thresh'])
    if not 0 <= free < occupied <= 1: raise MapFormatError('Require 0 <= free < occupied <= 1')
    return {**values, 'resolution': resolution, 'origin': origin, 'negate': negate, 'free_thresh': free, 'occupied_thresh': occupied}

def parse_pgm(raw):
    if not raw or len(raw) > MAX_IMAGE_BYTES: raise MapFormatError('PGM exceeds 8 MB or is empty')
    pos = 0
    def token():
        nonlocal pos
        while pos < len(raw):
            if raw[pos] in b' \t\r\n\v\f': pos += 1
            elif raw[pos] == 35:
                end = raw.find(b'\n', pos)
                pos = len(raw) if end < 0 else end + 1
            else: break
        start = pos
        while pos < len(raw) and raw[pos] not in b' \t\r\n\v\f#': pos += 1
        if start == pos or pos - start > 20: raise MapFormatError('Malformed PGM header or sample')
        return raw[start:pos]
    magic = token()
    if magic not in (b'P2', b'P5'): raise MapFormatError('Only P2 or P5 PGM images are supported')
    def integer():
        value = token()
        if not re.fullmatch(rb'[0-9]+', value): raise MapFormatError('PGM values must be unsigned integers')
        return int(value)
    width, height, maximum = integer(), integer(), integer()
    if width < 1 or height < 1 or width > 8192 or height > 8192 or width * height > MAX_CELLS: raise MapFormatError('PGM dimensions exceed one million cells')
    if not 1 <= maximum <= 65535: raise MapFormatError('Invalid PGM sample maximum')
    count = width * height
    if magic == b'P2':
        samples = [integer() for _ in range(count)]
        while pos < len(raw):
            if raw[pos] in b' \t\r\n\v\f': pos += 1
            elif raw[pos] == 35:
                end = raw.find(b'\n', pos); pos = len(raw) if end < 0 else end + 1
            else: raise MapFormatError('Extra PGM samples')
    else:
        if pos >= len(raw) or raw[pos] not in b' \t\r\n\v\f': raise MapFormatError('Missing PGM raster delimiter')
        # Consume exactly one separator (or CRLF); binary pixels can themselves be whitespace or '#'.
        step = 1 if maximum < 256 else 2
        # A CR delimiter followed by a LF-valued first pixel is valid binary
        # data. Prefer the single separator when its exact raster size matches.
        if len(raw)-pos-1 == count*step: pos += 1
        elif raw[pos:pos+2] == b'\r\n' and len(raw)-pos-2 == count*step: pos += 2
        else: pos += 1
        data = raw[pos:]
        if len(data) != count * step: raise MapFormatError('PGM raster size does not match dimensions')
        samples = list(data) if step == 1 else [int.from_bytes(data[i:i+2], 'big') for i in range(0, len(data), 2)]
    if any(v > maximum for v in samples): raise MapFormatError('PGM sample exceeds maximum')
    pixels = bytes(round(v * 255 / maximum) for v in samples)
    return width, height, maximum, samples, pixels

def import_pair(raw, metadata, image_name):
    if not image_name.lower().endswith('.pgm') or PurePosixPath(image_name).name != image_name: raise MapFormatError('Provide a PGM filename without a path')
    values = parse_metadata(metadata, image_name)
    width, height, maximum, samples, pixels = parse_pgm(raw)
    for key, actual in [('width', width), ('height', height)]:
        if key in values and (type(values[key]) != int or values[key] != actual): raise MapFormatError('Conflicting image dimensions')
    probabilities = [(v / maximum if values['negate'] else 1 - v / maximum) for v in samples]
    cells = [100 if p > values['occupied_thresh'] else 0 if p < values['free_thresh'] else -1 for p in probabilities]
    output = io.BytesIO(); Image.frombytes('L', (width, height), pixels).save(output, format='PNG')
    geometry = {k: values[k] for k in ('resolution', 'origin', 'negate', 'occupied_thresh', 'free_thresh')}
    return {**geometry, 'width': width, 'height': height, 'cells': cells, 'frame_id': 'map'}, output.getvalue()

def cell_center(geometry, col, row):
    width, height = geometry['width'], geometry['height']
    if type(col) != int or type(row) != int or not 0 <= col < width or not 0 <= row < height: raise MapFormatError('Point is outside the map')
    x, y, yaw = geometry['origin']; resolution = geometry['resolution']
    u, v = (col + .5) * resolution, (height - row - .5) * resolution
    return [x + math.cos(yaw)*u - math.sin(yaw)*v, y + math.sin(yaw)*u + math.cos(yaw)*v]
