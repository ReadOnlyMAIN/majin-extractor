"""Split a decoded map into shared assets and a Godot scene that places them.

The DDM stores a map as baked world-space geometry, without authoring
instances. Connected components that are copies of each other (same topology,
materials, UVs and vertex colors, related by a rotation, translation and
uniform scale) are written once and placed by transforms. Everything else stays
in one static GLB. All GLB files reference the same PNG textures.

Vertex RGB holds lighting baked for one position in the map, so it differs
between copies and is replaced by white. Vertex alpha (paint and blend weights)
is kept.
"""
from __future__ import annotations

from collections import defaultdict
import math
import shutil

try:
    from .glb_export import remove_redundant_surface_passes, split_objects, write_glb
except ImportError:
    from glb_export import remove_redundant_surface_passes, split_objects, write_glb

# A repeated component becomes an asset only when the triangles it saves are
# worth the extra scene nodes (and draw calls).
MIN_SAVED_TRIANGLES = 32
# Tolerances in source units, UV units and normal direction.
POSITION_TOLERANCE = 0.5
UV_TOLERANCE = 0.01
MIN_NORMAL_DOT = 0.98


def _subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    length = math.sqrt(_dot(a, a))
    return tuple(x / length for x in a) if length > 1e-12 else None


class _Component:
    def __init__(self, vertices, faces):
        self.faces = faces
        order = {}
        topology = []
        for part, triangle in faces:
            topology.append((part['material_index'],
                             tuple(order.setdefault(i, len(order)) for i in triangle)))
        self.vertices = [vertices[i] for i in order]
        self.key = tuple(topology)
        points = [v['position'] for v in self.vertices]
        self.centroid = tuple(sum(axis) / len(points) for axis in zip(*points))
        self.offsets = [_subtract(p, self.centroid) for p in points]
        self.radius = math.sqrt(sum(_dot(p, p) for p in self.offsets) / len(points))
        self.center = tuple((min(axis) + max(axis)) / 2 for axis in zip(*points))
        self._basis_indices = None

    def basis_indices(self):
        """Two vertices spanning a stable frame around the centroid."""
        if self._basis_indices is None:
            indices = range(len(self.offsets))
            first = max(indices, key=lambda i: _dot(self.offsets[i], self.offsets[i]))
            axis = self.offsets[first]
            second = max(indices, key=lambda i: _dot(*[_cross(axis, self.offsets[i])] * 2))
            self._basis_indices = first, second
        return self._basis_indices

    def frame(self, first, second):
        x = _unit(self.offsets[first])
        z = x and _unit(_cross(x, self.offsets[second]))
        return (x, _cross(z, x), z) if z else None


def _match(prototype, other):
    """Return ``(rotation rows, scale)`` mapping prototype offsets to other."""
    shift = None
    for a, b in zip(prototype.vertices, other.vertices):
        if a.get('color', 0xFFFFFFFF) != b.get('color', 0xFFFFFFFF):
            return None
        delta = _subtract(b.get('uv', (0.0, 0.0)), a.get('uv', (0.0, 0.0)))
        if shift is None:
            # Whole-tile offsets sample the same texels on repeating textures.
            shift = tuple(round(x) for x in delta)
        if any(abs(d - s) > UV_TOLERANCE for d, s in zip(delta, shift)):
            return None
    indices = prototype.basis_indices()
    source, target = prototype.frame(*indices), other.frame(*indices)
    if not source or not target or prototype.radius <= 0:
        return None
    rotation = tuple(tuple(sum(target[k][row] * source[k][column] for k in range(3))
                           for column in range(3)) for row in range(3))
    scale = other.radius / prototype.radius

    def rotate(vector):
        return tuple(_dot(row, vector) for row in rotation)

    for offset, expected in zip(prototype.offsets, other.offsets):
        if any(abs(scale * a - b) > POSITION_TOLERANCE
               for a, b in zip(rotate(offset), expected)):
            return None
    for a, b in zip(prototype.vertices, other.vertices):
        normal, expected = _unit(a.get('normal', (0, 1, 0))), _unit(b.get('normal', (0, 1, 0)))
        if normal and expected and _dot(rotate(normal), expected) < MIN_NORMAL_DOT:
            return None
    return rotation, scale


def find_families(vertices, faces_by_component):
    """Group copies; each family is ``[(component, rotation, scale), ...]``."""
    identity = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    buckets = defaultdict(list)
    for faces in faces_by_component:
        component = _Component(vertices, faces)
        families = buckets[component.key]
        for family in families:
            transform = _match(family[0][0], component)
            if transform:
                family.append((component, *transform))
                break
        else:
            families.append([(component, identity, 1.0)])
    return [family for families in buckets.values() for family in families]


def _write_part(path, vertices, faces, materials, name, scale, options):
    parts = {}
    for part, triangle in faces:
        parts.setdefault(id(part), part | {'triangles': []})['triangles'].append(triangle)
    used = {part['material_index'] for part in parts.values()}
    return write_glb(path, vertices, list(parts.values()),
                     [m for m in materials if m['index'] in used], name, scale,
                     mode='single', preserve_source_origin=True, **options)


def write_instanced_map(out_dir, vertices, mesh_parts, materials, map_name, scale,
                        image_data=None, excluded_materials=None, **options):
    """Write ``<map>.tscn``, ``<map>_static.glb`` and ``assets/*.glb``."""
    image_data = image_data or {}
    vertices = [v | {'color': v.get('color', 0xFFFFFFFF) | 0xFFFFFF00} for v in vertices]
    for relative, payload in image_data.items():
        destination = out_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
    mesh_parts = [p for p in mesh_parts
                  if p['material_index'] not in set(excluded_materials or ())]
    mesh_parts, filtering = remove_redundant_surface_passes(vertices, mesh_parts, materials)
    families = find_families(vertices, split_objects(vertices, mesh_parts, 'connected'))
    assets, static_faces = [], []
    for family in families:
        if (len(family) - 1) * len(family[0][0].faces) >= MIN_SAVED_TRIANGLES:
            assets.append(family)
        else:
            static_faces.extend(face for member in family for face in member[0].faces)
    assets.sort(key=lambda family: family[0][0].faces[0][1])

    asset_dir = out_dir / 'assets'
    if asset_dir.exists():
        # Asset numbering follows the source: drop files from an earlier export
        # that no longer exist, but keep Godot's import settings for the others.
        kept = {f'{map_name}_asset_{number:03d}.glb' for number in range(len(assets))}
        for stale in asset_dir.glob(f'{map_name}_asset_*.glb'):
            if stale.name not in kept:
                stale.unlink()
                stale.with_name(stale.name + '.import').unlink(missing_ok=True)
    asset_dir.mkdir(parents=True, exist_ok=True)

    resources, nodes = [], []

    def add_resource(identifier, relative):
        resources.append(f'[ext_resource type="PackedScene" path="{relative}" id="{identifier}"]')

    def add_node(name, identifier, transform=None):
        node = f'[node name="{name}" parent="." instance=ExtResource("{identifier}")]'
        if transform:
            node += '\ntransform = Transform3D(%s)' % ', '.join(f'{x:.9g}' for x in transform)
        nodes.append(node)

    if static_faces:
        static_name = f'{map_name}_static.glb'
        _write_part(out_dir / static_name, vertices, static_faces, materials,
                    f'{map_name}_static', scale,
                    options | {'image_data': image_data, 'image_uri_prefix': ''})
        add_resource('static', static_name)
        add_node('Static', 'static')

    instance_count = 0
    for number, family in enumerate(assets):
        prototype = family[0][0]
        name = f'{map_name}_asset_{number:03d}'
        local = list(vertices)
        for index in {i for _, triangle in prototype.faces for i in triangle}:
            local[index] = vertices[index] | {
                'position': _subtract(vertices[index]['position'], prototype.center)}
        _write_part(asset_dir / f'{name}.glb', local, prototype.faces, materials, name, scale,
                    options | {'image_data': image_data, 'image_uri_prefix': '../'})
        add_resource(f'a{number:03d}', f'assets/{name}.glb')
        pivot = _subtract(prototype.center, prototype.centroid)
        for copy, (member, rotation, factor) in enumerate(family):
            origin = [(member.centroid[row] + factor * _dot(rotation[row], pivot)) * scale
                      for row in range(3)]
            basis = [factor * value for row in rotation for value in row]
            add_node(f'Asset{number:03d}_{copy:03d}', f'a{number:03d}', basis + origin)
            instance_count += 1

    scene = f'{map_name}.tscn'
    (out_dir / scene).write_text('\n\n'.join(
        [f'[gd_scene load_steps={len(resources) + 1} format=3]', '\n'.join(resources),
         f'[node name="{map_name}" type="Node3D"]', *nodes]) + '\n', encoding='utf-8')
    return {
        'scene': scene, 'separation': 'instances', 'asset_count': len(assets),
        'instance_count': instance_count,
        'object_count': instance_count + bool(static_faces),
        'mesh_count': len(assets) + bool(static_faces),
        'triangle_count': sum(len(p['triangles']) for p in mesh_parts),
        'stored_triangle_count': len(static_faces) + sum(len(f[0][0].faces) for f in assets),
        **filtering,
    }
