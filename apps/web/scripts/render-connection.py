"""Render the original homepage GLB with Blender; no browser or runtime dependency.

blender --background --factory-startup --python render-connection.py -- model.glb output.png
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

model_path, output_path = map(lambda p: str(Path(p).resolve()), sys.argv[sys.argv.index("--") + 1:])
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=model_path)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x = 1400
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = output_path
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.08, 0.10, 0.18, 1)
scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.18
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0.25

def aim(obj):
    obj.rotation_euler = (Vector((0, 0, 0)) - obj.location).to_track_quat("-Z", "Y").to_euler()

bpy.ops.object.camera_add(location=(0, -8.3, 0))
camera = bpy.context.object
camera.data.sensor_fit = "VERTICAL"
camera.data.sensor_height = 32
camera.data.lens = 32 / (2 * math.tan(math.radians(17)))
aim(camera)
scene.camera = camera

def softbox(name, position, color, energy, size, height):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.color = color
    data.shape = "RECTANGLE"
    data.size = size
    data.size_y = height
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    aim(obj)

softbox("Broad studio key", (-3.5, -4.0, 4), (0.85, 0.92, 1), 1100, 4.5, 3.2)
softbox("Cool edge", (3.5, -1.5, 1.5), (0.4, 0.55, 1), 1000, 3.0, 4.0)
softbox("Violet reflection", (-2, 2.5, 1), (0.65, 0.48, 1), 950, 3.5, 2.0)
softbox("Low fill", (0, -2.5, -3), (0.65, 0.78, 1), 350, 3.0, 1.0)
bpy.ops.render.render(write_still=True)
