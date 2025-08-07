# coding: utf-8
# Version: 14_RC1_With_Icon_Fix (Based on Snap to Center & Overlap)
bl_info = {
    "name": "Mouse Scatter Tool (RC1)",
    "blender": (3, 0, 0), # Mindestversion
    "category": "Object",
    "author": "Your Name & Gemini",
    "version": (1, 4, 2), # Updated version number
    "location": "View3D > Sidebar > PhysicalTool Tab",
    "description": "Places objects via mouse click/drag with physics, stacking, and overlap prevention.",
    "warning": "",
    "doc_url": "",
    "tracker_url": "",
}

import bpy
import random
from mathutils import Vector, Euler, Matrix
from mathutils.bvhtree import BVHTree
from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d
import math
import time
import os # Added for icon path
import bpy.utils.previews # Added for icon loading

# --- Global Preview Collection for Icon ---
icons_dict = None

# --- PropertyGroup for individual scatter object entries in the list ---
class ScatterObjectEntry(bpy.types.PropertyGroup):
    """An entry in the list of objects to scatter."""
    obj: bpy.props.PointerProperty(
        name="Object",
        type=bpy.types.Object,
        description="Ein Objekt zur zufälligen Auswahl für das Scattering"
    )

# --- Main Settings PropertyGroup ---
class MouseScatterSettings(bpy.types.PropertyGroup):
    """
    Speichert Einstellungen für den Mouse Scatter Operator.
    Zugriff über context.scene.mouse_scatter_settings
    """
    scatter_objects_list: bpy.props.CollectionProperty(
        type=ScatterObjectEntry,
        name="Objects to Scatter"
    )
    active_scatter_object_index: bpy.props.IntProperty(
        name="Active Scatter Object Index",
        default=0
    )
    ground_object: bpy.props.PointerProperty(
        name="Ground Mesh", type=bpy.types.Object,
        description="Das Objekt, gegen das für die Platzierung gestrahlt wird (im OBJECT-Modus)",
        poll=lambda self, object: object.type == 'MESH'
    )
    raycast_mode: bpy.props.EnumProperty(
        name="Raycast Mode",
        items=[
            ('VIEW', "From View (Flat Grid)", "Ablegen auf Z=0-Ebene basierend auf der Ansicht"),
            ('VIEW_DEPTH', "From View (Raycast)", "Raycast von der Ansichtsrichtung in die Szene"),
            ('OBJECT', "To Ground Object", "Raycast gegen ein spezifisch definiertes Ground-Mesh")
        ],
        default='VIEW_DEPTH',
        description="Bestimmt, wie die Platzierungsposition gefunden wird"
    )
    # --- Placement Mode ---
    use_brush_mode: bpy.props.BoolProperty(
        name="Brush Mode (Click & Drag)", default=False,
        description="Platziert Objekte kontinuierlich beim Ziehen der Maus"
    )
    brush_spacing: bpy.props.FloatProperty(
        name="Brush Spacing", default=0.5, min=0.01,
        description="Minimaler Abstand zwischen platzierten Objekten im Brush-Modus"
    )
    # --- Instancing Option ---
    use_instancing: bpy.props.BoolProperty(
        name="Use Instancing", default=False,
        description="Platziert Instanzen statt Kopien (schneller, weniger Speicher). Benötigt 'Prepare Instances' vor der Physik-Simulation!"
    )
    # --- Randomization & Stacking ---
    use_scatter_on_scatter: bpy.props.BoolProperty(
        name="Scatter on Scatters (Stacking)", default=True,
        description="Versucht, Objekte auf bereits platzierten Objekten zu platzieren (funktioniert am besten im 'From View (Raycast)'-Modus)"
    )
    snap_to_center_on_stack: bpy.props.BoolProperty(
        name="Snap to Center on Stack", default=False,
        description="Positioniert das Objekt beim Stacken über der Mitte des Zielobjekts, nicht über dem Mauszeiger"
    )
    # --- Overlap Prevention ---
    prevent_overlap: bpy.props.BoolProperty(
        name="Prevent Overlap", default=False,
        description="Verhindert das Platzieren, wenn das neue Objekt mit vorhandenen Physik-Objekten überlappen würde (kann Performance beeinträchtigen)"
    )
    overlap_check_distance: bpy.props.FloatProperty(
        name="Overlap Check Distance", default=10.0, min=0.1, soft_max=50.0,
        description="Maximaler Abstand, in dem Objekte auf Überlappung geprüft werden (Performance-Optimierung)"
    )
    # --- Height / Rotation / Scale ---
    height_min: bpy.props.FloatProperty(name="Min Height Offset", default=0.1, min=0.0, precision=4, description="Minimaler Höhenversatz")
    height_max: bpy.props.FloatProperty(name="Max Height Offset", default=0.3, min=0.0, precision=4, description="Maximaler Höhenversatz")
    rot_x_min: bpy.props.FloatProperty(name="Min X Rotation (deg)", default=0.0, description="Minimale X-Rotation")
    rot_x_max: bpy.props.FloatProperty(name="Max X Rotation (deg)", default=0.0, description="Maximale X-Rotation")
    rot_y_min: bpy.props.FloatProperty(name="Min Y Rotation (deg)", default=0.0, description="Minimale Y-Rotation")
    rot_y_max: bpy.props.FloatProperty(name="Max Y Rotation (deg)", default=0.0, description="Maximale Y-Rotation")
    rot_z_min: bpy.props.FloatProperty(name="Min Z Rotation (deg)", default=-15.0, description="Minimale Z-Rotation")
    rot_z_max: bpy.props.FloatProperty(name="Max Z Rotation (deg)", default=15.0, description="Maximale Z-Rotation")
    scale_min: bpy.props.FloatProperty(name="Min Scale Multiplier", default=0.9, min=0.01, description="Minimaler Skalierungsfaktor")
    scale_max: bpy.props.FloatProperty(name="Max Scale Multiplier", default=1.1, min=0.01, description="Maximaler Skalierungsfaktor")


# --- Operators to manage the list of scatter objects ---
class OBJECT_OT_add_scatter_object_entry(bpy.types.Operator):
    bl_idname = "scatter_list.add_entry"; bl_label = "Add Empty Slot"; bl_options = {'REGISTER', 'UNDO'}
    def execute(self, context): settings = context.scene.mouse_scatter_settings; settings.scatter_objects_list.add(); settings.active_scatter_object_index = len(settings.scatter_objects_list) - 1; return {'FINISHED'}
class OBJECT_OT_remove_scatter_object_entry(bpy.types.Operator):
    bl_idname = "scatter_list.remove_entry"; bl_label = "Remove Selected Slot"; bl_options = {'REGISTER', 'UNDO'}
    @classmethod
    def poll(cls, context): settings = context.scene.mouse_scatter_settings; return len(settings.scatter_objects_list) > 0 and 0 <= settings.active_scatter_object_index < len(settings.scatter_objects_list)
    def execute(self, context):
        settings = context.scene.mouse_scatter_settings; index = settings.active_scatter_object_index
        if 0 <= index < len(settings.scatter_objects_list):
            settings.scatter_objects_list.remove(index); list_len = len(settings.scatter_objects_list)
            if list_len == 0: settings.active_scatter_object_index = 0
            elif index >= list_len: settings.active_scatter_object_index = list_len - 1
        else: self.report({'WARNING'}, "Invalid index selected for removal."); return {'CANCELLED'}
        return {'FINISHED'}
class OBJECT_OT_move_scatter_object_entry(bpy.types.Operator):
    bl_idname = "scatter_list.move_entry"; bl_label = "Move Scatter Object Slot"; bl_options = {'REGISTER', 'UNDO'}; direction: bpy.props.EnumProperty(items=(('UP', 'Up', ''), ('DOWN', 'Down', '')), name="Direction")
    @classmethod
    def poll(cls, context): settings = context.scene.mouse_scatter_settings; return len(settings.scatter_objects_list) > 1 and 0 <= settings.active_scatter_object_index < len(settings.scatter_objects_list)
    def execute(self, context):
        settings = context.scene.mouse_scatter_settings; index = settings.active_scatter_object_index
        if not (0 <= index < len(settings.scatter_objects_list)): self.report({'WARNING'}, "Invalid index selected for moving."); return {'CANCELLED'}
        if self.direction == 'UP' and index > 0: settings.scatter_objects_list.move(index, index - 1); settings.active_scatter_object_index -= 1
        elif self.direction == 'DOWN' and index < len(settings.scatter_objects_list) - 1: settings.scatter_objects_list.move(index, index + 1); settings.active_scatter_object_index += 1
        return {'FINISHED'}
class OBJECT_OT_add_selected_to_scatter_list(bpy.types.Operator):
    bl_idname = "scatter_list.add_selected"; bl_label = "Add Selected from Viewport"; bl_options = {'REGISTER', 'UNDO'}
    @classmethod
    def poll(cls, context): return any(obj.type == 'MESH' for obj in context.selected_objects)
    def execute(self, context):
        settings = context.scene.mouse_scatter_settings; added_count = 0; existing_objs = {entry.obj for entry in settings.scatter_objects_list if entry.obj}
        for obj in context.selected_objects:
            if obj.type == 'MESH' and obj not in existing_objs: new_entry = settings.scatter_objects_list.add(); new_entry.obj = obj; existing_objs.add(obj); added_count += 1
        if added_count > 0: self.report({'INFO'}, f"{added_count} Objekt(e) zur Scatter-Liste hinzugefügt.")
        else: self.report({'INFO'}, "Keine neuen geeigneten Objekte ausgewählt oder bereits in der Liste.")
        return {'FINISHED'}
class OBJECT_OT_clear_scatter_list(bpy.types.Operator):
    bl_idname = "scatter_list.clear_all"; bl_label = "Remove All Objects"; bl_options = {'REGISTER', 'UNDO'}
    @classmethod
    def poll(cls, context): settings = context.scene.mouse_scatter_settings; return len(settings.scatter_objects_list) > 0
    def execute(self, context):
        settings = context.scene.mouse_scatter_settings
        if len(settings.scatter_objects_list) > 0: settings.scatter_objects_list.clear(); settings.active_scatter_object_index = 0; self.report({'INFO'}, "Scatter-Liste geleert.")
        return {'FINISHED'}

class OBJECT_OT_prepare_scatter_instances(bpy.types.Operator):
    bl_idname = "scatter_list.prepare_instances"; bl_label = "Prepare Instances for Physics"; bl_description = "Converts scatter instances to real objects and adds Rigid Body. Needed before simulation/baking if 'Use Instancing' was enabled"; bl_options = {'REGISTER', 'UNDO'}
    _original_active = None; _original_selected = []
    @classmethod
    def poll(cls, context):
        for obj in context.scene.objects:
            if obj.get("is_scatter_instance", False): return True
        return False
    def execute(self, context):
        self._original_active = context.view_layer.objects.active; self._original_selected = context.selected_objects[:]; bpy.ops.object.select_all(action='DESELECT'); prepared_count = 0
        instances_to_prepare = [obj for obj in context.scene.objects if obj.get("is_scatter_instance", False)]
        if not instances_to_prepare: self.report({'INFO'}, "Keine Scatter-Instanzen zum Vorbereiten gefunden."); self._restore_selection(context); return {'CANCELLED'}

        phys_settings = getattr(context.scene, 'physical_tool_settings', None)
        default_mass = phys_settings.mass if phys_settings else 1.0
        default_shape = phys_settings.collision_shape if phys_settings else 'CONVEX_HULL'
        default_margin = phys_settings.collision_margin if phys_settings else 0.001

        for obj in instances_to_prepare:
            if obj.name not in context.view_layer.objects: continue
            obj.select_set(True); context.view_layer.objects.active = obj
            try: bpy.ops.object.make_single_user(object=True, obdata=True)
            except RuntimeError as e: self.report({'WARNING'}, f"Konnte '{obj.name}' nicht 'single user' machen: {e}"); obj.select_set(False); continue
            try:
                bpy.ops.rigidbody.object_add(); rb = obj.rigid_body
                if rb:
                    rb.type = 'ACTIVE'; rb.mass = default_mass; rb.collision_shape = default_shape;
                    rb.use_margin = True; rb.collision_margin = default_margin;
                    rb.linear_damping = 0.04; rb.angular_damping = 0.1
                    if "is_scatter_instance" in obj: del obj["is_scatter_instance"]
                    prepared_count += 1
                else: self.report({'WARNING'}, f"Konnte Rigid Body zu '{obj.name}' nicht hinzufügen.")
            except Exception as e: self.report({'ERROR'}, f"Fehler beim Hinzufügen/Konfigurieren von Rigid Body zu '{obj.name}': {e}")
            finally:
                if obj.name in context.view_layer.objects: obj.select_set(False)
        self._restore_selection(context); self.report({'INFO'}, f"{prepared_count} Instanz(en) für Physik vorbereitet.")
        return {'FINISHED'}
    def _restore_selection(self, context):
        bpy.ops.object.select_all(action='DESELECT')
        for obj in self._original_selected:
            if obj and obj.name in context.view_layer.objects:
                try: obj.select_set(True)
                except ReferenceError: pass
        if self._original_active and self._original_active.name in context.view_layer.objects:
            try: context.view_layer.objects.active = self._original_active
            except ReferenceError: pass

# --- Main Scatter Operator ---
class OBJECT_OT_mouse_scatter(bpy.types.Operator):
    bl_idname = "object.mouse_scatter"; bl_label = "Mouse Scatter with Physics"; bl_options = {'REGISTER', 'UNDO'}
    _ghost: bpy.types.Object = None; _timer: bpy.types.Timer = None; _mouse_x: int = 0; _mouse_y: int = 0
    _current_scatter_source_obj: bpy.types.Object = None; _is_dragging: bool = False; _last_placed_loc: Vector = None
    _last_overlap_report_time = 0

    def get_random_scatter_object(self, settings):
        if not settings.scatter_objects_list: return None
        valid_objects = [entry.obj for entry in settings.scatter_objects_list if entry.obj is not None]
        if not valid_objects: return None
        return random.choice(valid_objects)

    def modal(self, context, event):
        settings = context.scene.mouse_scatter_settings
        if context.area: context.area.tag_redraw()
        if event.type == 'ESC': self.finish(context); return {'CANCELLED'}
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'RIGHTMOUSE'}: return {'PASS_THROUGH'}

        if event.type == 'MOUSEMOVE':
            self._mouse_x = event.mouse_region_x; self._mouse_y = event.mouse_region_y
            self.update_preview(context, settings)
            if settings.use_brush_mode and self._is_dragging:
                if self._ghost and not self._ghost.hide_get():
                    if self._last_placed_loc:
                        distance = (self._ghost.location - self._last_placed_loc).length
                        if distance < settings.brush_spacing: return {'RUNNING_MODAL'}
                    new_loc = self.place_instance(context, settings, self._mouse_x, self._mouse_y)
                    if new_loc:
                        self._last_placed_loc = new_loc
                        self._current_scatter_source_obj = self.get_random_scatter_object(settings)
                        if self._current_scatter_source_obj: self.create_preview(context, settings)
                        else: self.remove_ghost_object()
            return {'RUNNING_MODAL'}

        elif event.type == 'TIMER': self.update_preview(context, settings); return {'RUNNING_MODAL'}

        if event.type == 'LEFTMOUSE':
            if event.value == 'PRESS':
                if settings.use_brush_mode:
                    self._is_dragging = True
                    placed_loc = self.place_instance(context, settings, self._mouse_x, self._mouse_y)
                    if placed_loc: self._last_placed_loc = placed_loc
                else: self.place_instance(context, settings, self._mouse_x, self._mouse_y)
                self._current_scatter_source_obj = self.get_random_scatter_object(settings)
                if self._current_scatter_source_obj:
                    self.create_preview(context, settings); self.update_preview(context, settings)
                else: self.remove_ghost_object()
                return {'RUNNING_MODAL'}
            elif event.value == 'RELEASE':
                if self._is_dragging: self._is_dragging = False; self._last_placed_loc = None
                return {'RUNNING_MODAL'}
        return {'RUNNING_MODAL'}

    def invoke(self, context, event):
        settings = context.scene.mouse_scatter_settings
        self._mouse_x = event.mouse_region_x; self._mouse_y = event.mouse_region_y; self._is_dragging = False; self._last_placed_loc = None
        self._last_overlap_report_time = 0
        if not settings.scatter_objects_list or not any(entry.obj for entry in settings.scatter_objects_list): self.report({'ERROR'}, "Keine Scatter-Objekte."); return {'CANCELLED'}
        self._current_scatter_source_obj = self.get_random_scatter_object(settings)
        if not self._current_scatter_source_obj: self.report({'ERROR'}, "Keine gültigen Scatter-Objekte."); return {'CANCELLED'}
        if settings.raycast_mode == 'OBJECT':
            if not settings.ground_object: self.report({'ERROR'}, "Ground-Objekt fehlt."); return {'CANCELLED'}
            elif settings.ground_object.type != 'MESH': self.report({'ERROR'}, "Ground-Objekt muss Mesh sein."); return {'CANCELLED'}
        if not self.create_preview(context, settings): return {'CANCELLED'}
        wm = context.window_manager; self._timer = wm.event_timer_add(0.05, window=context.window); wm.modal_handler_add(self); context.window.cursor_modal_set('PAINT_CROSS')
        return {'RUNNING_MODAL'}

    def remove_ghost_object(self):
        if self._ghost:
            if self._ghost.name in bpy.data.objects: bpy.data.objects.remove(self._ghost, do_unlink=True)
            self._ghost = None

    def finish(self, context):
        self.remove_ghost_object();
        if self._timer: context.window_manager.event_timer_remove(self._timer); self._timer = None
        context.window.cursor_modal_restore(); self._is_dragging = False; self._last_placed_loc = None
        if context.area: context.area.tag_redraw()

    def create_preview(self, context, settings):
        self.remove_ghost_object()
        if not self._current_scatter_source_obj:
            self._current_scatter_source_obj = self.get_random_scatter_object(settings)
            if not self._current_scatter_source_obj: return False
        source_obj = self._current_scatter_source_obj
        try:
            ghost = source_obj.copy()
            if ghost.data == source_obj.data: ghost.data = source_obj.data.copy()
            ghost.name = "MouseScatter_GhostPreview"; ghost.display_type = 'WIRE'; ghost.hide_render = True
            ghost.color = (1.0, 1.0, 1.0, 1.0) # Initialize color
            if ghost.rigid_body:
                original_active = context.view_layer.objects.active; is_active_ghost = (original_active == ghost)
                context.view_layer.objects.active = ghost
                try: bpy.ops.rigidbody.object_remove()
                except RuntimeError: pass
                finally:
                    if not is_active_ghost and original_active and original_active.name in context.view_layer.objects:
                        context.view_layer.objects.active = original_active
            context.collection.objects.link(ghost); self._ghost = ghost
            self.update_preview(context, settings); return True
        except Exception as e:
            self.report({'ERROR'}, f"Vorschauobjekt konnte nicht erstellt oder verlinkt werden: {e}")
            if 'ghost' in locals() and ghost and ghost.name in bpy.data.objects: bpy.data.objects.remove(ghost, do_unlink=True)
            self._ghost = None; return False

    def update_preview(self, context, settings):
        if not self._ghost: return
        hit, location, normal, hit_object = self.mouse_raycast(context, settings, self._mouse_x, self._mouse_y)
        self._ghost.hide_set(not hit)
        if hit and location:
            height_offset_val = random.uniform(settings.height_min, settings.height_max)
            rot_x_rad = math.radians(random.uniform(settings.rot_x_min, settings.rot_x_max))
            rot_y_rad = math.radians(random.uniform(settings.rot_y_min, settings.rot_y_max))
            rot_z_rad = math.radians(random.uniform(settings.rot_z_min, settings.rot_z_max))
            scale_val = random.uniform(settings.scale_min, settings.scale_max)
            if normal is None or normal.length == 0: normal = Vector((0.0, 0.0, 1.0))
            placement_normal = normal.normalized()
            ghost_dims_scaled = Vector(self._ghost.dimensions) * scale_val if self._ghost else Vector((1,1,1)) * scale_val
            final_location = location + placement_normal * (ghost_dims_scaled.z / 2.0 + height_offset_val)
            final_rotation = Euler((rot_x_rad, rot_y_rad, rot_z_rad), 'XYZ')
            is_stackable = (settings.use_scatter_on_scatter and hit_object and hit_object.rigid_body and hit_object.rigid_body.type == 'ACTIVE' and (not hit_object.get("is_scatter_instance", False)))
            if is_stackable:
                depsgraph = context.evaluated_depsgraph_get()
                hit_object_eval = hit_object.evaluated_get(depsgraph)
                ghost_eval = self._ghost.evaluated_get(depsgraph)
                if hit_object_eval and ghost_eval:
                    hit_dims = hit_object_eval.dimensions
                    ghost_dims_scaled = Vector(ghost_eval.dimensions) * scale_val
                    if settings.snap_to_center_on_stack:
                        z_offset = hit_dims.z * 0.5
                        base_location = hit_object.matrix_world.translation
                        final_location = base_location + Vector((0.0, 0.0, z_offset + (ghost_dims_scaled.z / 2.0) + height_offset_val))
                        final_rotation = Euler((0.0, 0.0, rot_z_rad), 'XYZ')
                    else:
                        z_offset = hit_dims.z * 0.5
                        scatter_hit_offset = placement_normal * z_offset
                        final_location = location + scatter_hit_offset + placement_normal * (ghost_dims_scaled.z / 2.0 + height_offset_val)
                        final_rotation = Euler((rot_x_rad, rot_y_rad, rot_z_rad), 'XYZ')
            self._ghost.location = final_location
            self._ghost.rotation_mode = 'XYZ'
            self._ghost.rotation_euler = final_rotation
            self._ghost.scale = (scale_val, scale_val, scale_val)
            try: context.view_layer.update()
            except Exception as e: print(f"Error during view_layer.update in update_preview: {e}")
            if settings.prevent_overlap:
                if self.check_overlap_simple(self._ghost, context, settings): self._ghost.color = (1.0, 0.0, 0.0, 1.0)
                else: self._ghost.color = (0.0, 1.0, 0.0, 1.0)
            else: self._ghost.color = (1.0, 1.0, 1.0, 1.0)

    def check_overlap_simple(self, ghost_obj, context, settings):
        if not ghost_obj or not ghost_obj.data: return False
        depsgraph = context.evaluated_depsgraph_get()
        ghost_eval = ghost_obj.evaluated_get(depsgraph)
        if not ghost_eval: return False
        try:
            if hasattr(ghost_eval, 'bound_box_world'): ghost_min = Vector(ghost_eval.bound_box_world[0]); ghost_max = Vector(ghost_eval.bound_box_world[6])
            else: ghost_bbox_corners = [ghost_eval.matrix_world @ Vector(corner) for corner in ghost_eval.bound_box]; ghost_min = Vector(map(min, zip(*ghost_bbox_corners))); ghost_max = Vector(map(max, zip(*ghost_bbox_corners)))
        except (ReferenceError, AttributeError): return False
        check_dist_sq = settings.overlap_check_distance * settings.overlap_check_distance
        for obj in context.scene.objects:
            if obj == ghost_obj or obj == settings.ground_object or obj.get("is_scatter_instance", False) or obj.type != 'MESH' or not obj.visible_get(view_layer=context.view_layer): continue
            if not obj.rigid_body or obj.rigid_body.type != 'ACTIVE': continue
            dist_sq = (obj.matrix_world.translation - ghost_obj.location).length_squared
            if dist_sq > check_dist_sq: continue
            target_eval = obj.evaluated_get(depsgraph)
            if not target_eval: continue
            try:
                if hasattr(target_eval, 'bound_box_world'): target_min = Vector(target_eval.bound_box_world[0]); target_max = Vector(target_eval.bound_box_world[6])
                else: target_bbox_corners = [target_eval.matrix_world @ Vector(corner) for corner in target_eval.bound_box]; target_min = Vector(map(min, zip(*target_bbox_corners))); target_max = Vector(map(max, zip(*target_bbox_corners)))
            except (ReferenceError, AttributeError): continue
            if all(ghost_min[i] < target_max[i] and ghost_max[i] > target_min[i] for i in range(3)): return True
        return False

    def check_overlap_bvh(self, ghost_obj, context, settings):
        if not ghost_obj or not ghost_obj.data: return False
        depsgraph = context.evaluated_depsgraph_get()
        ghost_eval = ghost_obj.evaluated_get(depsgraph)
        if not ghost_eval or not ghost_eval.data or not hasattr(ghost_eval.data, 'polygons') or not ghost_eval.data.polygons: return False
        try: bvh_ghost = BVHTree.FromObject(ghost_eval, depsgraph, deform=True, cage=False)
        except (RuntimeError, Exception) as e: print(f"Error creating BVH for ghost {ghost_obj.name}: {e}"); return False
        check_dist_sq = settings.overlap_check_distance * settings.overlap_check_distance
        potential_targets = []
        for obj in context.scene.objects:
            if obj == ghost_obj or obj == settings.ground_object or obj.get("is_scatter_instance", False) or obj.type != 'MESH' or not obj.visible_get(view_layer=context.view_layer): continue
            if not obj.rigid_body or obj.rigid_body.type != 'ACTIVE': continue
            if (obj.matrix_world.translation - ghost_obj.location).length_squared <= check_dist_sq: potential_targets.append(obj)
        for target_obj in potential_targets:
            target_eval = target_obj.evaluated_get(depsgraph)
            if not target_eval or not target_eval.data or not hasattr(target_eval.data, 'polygons') or not target_eval.data.polygons: continue
            try: bvh_target = BVHTree.FromObject(target_eval, depsgraph, deform=True, cage=False)
            except (RuntimeError, Exception) as e: print(f"Error creating BVH for target {target_obj.name}: {e}"); continue
            if bvh_ghost.overlap(bvh_target): return True
        return False

    def place_instance(self, context, settings, mouse_x, mouse_y):
        if not self._ghost or self._ghost.hide_get(): return None
        if not self._current_scatter_source_obj: return None
        if settings.prevent_overlap:
            if self.check_overlap_bvh(self._ghost, context, settings):
                current_time = time.time()
                if current_time - self._last_overlap_report_time > 1.0: self.report({'INFO'}, "Platzierung verhindert: Überlappung erkannt."); self._last_overlap_report_time = current_time
                return None
        source_obj = self._current_scatter_source_obj; new_instance = None
        try:
            if settings.use_instancing: new_instance = bpy.data.objects.new(f"{source_obj.name}_inst", source_obj.data); new_instance["is_scatter_instance"] = True
            else: new_instance = source_obj.copy(); new_instance.data = source_obj.data.copy() if new_instance.data == source_obj.data else new_instance.data
            new_instance.matrix_world = self._ghost.matrix_world.copy(); context.collection.objects.link(new_instance); context.view_layer.update()
        except Exception as e:
            self.report({'ERROR'}, f"Instanz/Kopie konnte nicht erstellt oder verlinkt werden: {e}")
            if new_instance and new_instance.name in bpy.data.objects: bpy.data.objects.remove(new_instance, do_unlink=True)
            return None
        if not settings.use_instancing:
            original_active = context.view_layer.objects.active; original_selected = context.selected_objects[:]
            bpy.ops.object.select_all(action='DESELECT'); new_instance.select_set(True); context.view_layer.objects.active = new_instance
            try:
                bpy.ops.rigidbody.object_add(); rb = new_instance.rigid_body
                if rb:
                    phys_settings = getattr(context.scene, 'physical_tool_settings', None)
                    rb.type = 'ACTIVE'; rb.mass = phys_settings.mass if phys_settings else 1.0; rb.collision_shape = phys_settings.collision_shape if phys_settings else 'CONVEX_HULL'
                    rb.use_margin = True; rb.collision_margin = phys_settings.collision_margin if phys_settings else 0.001; rb.linear_damping = 0.04; rb.angular_damping = 0.1
                    context.view_layer.update()
                else: self.report({'WARNING'}, f"Rigid Body konnte nicht zu '{new_instance.name}' hinzugefügt werden.")
            except Exception as e: self.report({'ERROR'}, f"Fehler beim Hinzufügen von Rigid Body zu '{new_instance.name}': {e}")
            finally:
                if new_instance.select_get(): new_instance.select_set(False)
                for obj_sel in original_selected:
                    if obj_sel and obj_sel.name in context.view_layer.objects:
                        try: obj_sel.select_set(True)
                        except ReferenceError: pass
                if original_active and original_active.name in context.view_layer.objects:
                    try: context.view_layer.objects.active = original_active
                    except ReferenceError: pass
        return new_instance.location.copy()

    def mouse_raycast(self, context, settings, mouse_x, mouse_y):
        region = context.region; rv3d = context.region_data
        if not region or not rv3d: return False, None, None, None
        coord = (mouse_x, mouse_y)
        try: origin = region_2d_to_origin_3d(region, rv3d, coord); direction = region_2d_to_vector_3d(region, rv3d, coord)
        except ValueError: return False, None, None, None
        if not origin or not direction or direction.length == 0: return False, None, None, None
        original_ghost_hide_state = None; ghost_was_valid_and_hidden = False
        if self._ghost and self._ghost.name in bpy.data.objects:
            try: original_ghost_hide_state = self._ghost.hide_get(); self._ghost.hide_set(True); ghost_was_valid_and_hidden = True
            except ReferenceError: self._ghost = None
        hit_success_final = False; loc_final, norm_final, obj_hit_final = None, None, None
        depsgraph = context.evaluated_depsgraph_get()
        try:
            if settings.raycast_mode == 'VIEW':
                if direction.z != 0: t = -origin.z / direction.z;
                if t > 0.0001: loc_final = origin + t * direction; norm_final = Vector((0.0, 0.0, 1.0)); obj_hit_final = None; hit_success_final = True
            elif settings.raycast_mode == 'VIEW_DEPTH':
                hit_success, loc, norm, _, obj_hit, _ = context.scene.ray_cast(depsgraph, origin, direction)
                if hit_success and not (self._ghost and obj_hit == self._ghost): loc_final = loc; norm_final = norm.normalized() if norm and norm.length > 0.0001 else Vector((0.0,0.0,1.0)); obj_hit_final = obj_hit; hit_success_final = True
            elif settings.raycast_mode == 'OBJECT':
                ground_obj = settings.ground_object
                if ground_obj and ground_obj.type == 'MESH':
                    eval_ground_obj = ground_obj.evaluated_get(depsgraph)
                    if eval_ground_obj and eval_ground_obj.data and hasattr(eval_ground_obj.data, 'polygons') and eval_ground_obj.data.polygons:
                        inv_matrix = eval_ground_obj.matrix_world.inverted(); origin_obj_space = inv_matrix @ origin; direction_obj_space = inv_matrix.to_3x3() @ direction
                        obj_hit_success, loc_obj_space, norm_obj_space, _ = eval_ground_obj.ray_cast(origin_obj_space, direction_obj_space, distance=10000.0)
                        if obj_hit_success:
                            loc_final = eval_ground_obj.matrix_world @ loc_obj_space
                            norm_final = (eval_ground_obj.matrix_world.to_3x3().inverted_safe().transposed() @ norm_obj_space).normalized() if norm_obj_space and norm_obj_space.length > 0.0001 else Vector((0.0,0.0,1.0))
                            obj_hit_final = ground_obj; hit_success_final = True
        except Exception as e: print(f"Error during raycast operation: {e}")
        finally:
            if ghost_was_valid_and_hidden and self._ghost and self._ghost.name in bpy.data.objects:
                try: self._ghost.hide_set(original_ghost_hide_state)
                except ReferenceError: self._ghost = None
        return hit_success_final, loc_final, norm_final, obj_hit_final


# --- UI Panel ---
class VIEW3D_PT_mouse_scatter(bpy.types.Panel):
    bl_label = "Mouse Scatter Tool"; bl_idname = "VIEW3D_PT_mouse_scatter"; bl_space_type = 'VIEW_3D'; bl_region_type = 'UI'; bl_category = 'PhysicalTool'
    def draw(self, context):
        layout = self.layout; settings = context.scene.mouse_scatter_settings

        if icons_dict and "plt_icon" in icons_dict:
            layout.template_icon(icon_value=icons_dict["plt_icon"].icon_id, scale=7.0)
        layout.separator()

        layout.label(text="Scatter Settings:"); layout.prop(settings, "raycast_mode")
        if settings.raycast_mode == 'OBJECT': layout.prop(settings, "ground_object")
        layout.prop(settings, "use_brush_mode")
        if settings.use_brush_mode: layout.prop(settings, "brush_spacing")
        layout.prop(settings, "use_instancing")
        if settings.use_instancing: layout.operator(OBJECT_OT_prepare_scatter_instances.bl_idname, icon='MOD_INSTANCE')
        layout.separator()
        layout.label(text="Objects to Scatter:")
        row = layout.row(align=True); row.operator(OBJECT_OT_add_selected_to_scatter_list.bl_idname, icon='SELECT_SET', text="Add Selected"); row.operator(OBJECT_OT_clear_scatter_list.bl_idname, icon='TRASH', text="Clear List")
        row_list = layout.row(); row_list.template_list("UI_UL_list", "scatter_objects_list_ul", settings, "scatter_objects_list", settings, "active_scatter_object_index", rows=3)
        col_list_btns = row_list.column(align=True); col_list_btns.operator(OBJECT_OT_add_scatter_object_entry.bl_idname, icon='ADD', text=""); col_list_btns.operator(OBJECT_OT_remove_scatter_object_entry.bl_idname, icon='REMOVE', text=""); col_list_btns.separator()
        op_up = col_list_btns.operator(OBJECT_OT_move_scatter_object_entry.bl_idname, icon='TRIA_UP', text=""); op_up.direction = 'UP'; op_down = col_list_btns.operator(OBJECT_OT_move_scatter_object_entry.bl_idname, icon='TRIA_DOWN', text=""); op_down.direction = 'DOWN'
        if 0 <= settings.active_scatter_object_index < len(settings.scatter_objects_list): layout.prop(settings.scatter_objects_list[settings.active_scatter_object_index], "obj", text="Selected Object")
        layout.separator()
        layout.label(text="Randomization & Placement:")
        col = layout.column(align=True)
        col.prop(settings, "use_scatter_on_scatter")
        if settings.use_scatter_on_scatter: col.prop(settings, "snap_to_center_on_stack")
        col.prop(settings, "prevent_overlap")
        if settings.prevent_overlap: col.prop(settings, "overlap_check_distance")
        row = col.row(align=True); row.prop(settings, "height_min"); row.prop(settings, "height_max")
        row = col.row(align=True); row.prop(settings, "rot_x_min"); row.prop(settings, "rot_x_max")
        row = col.row(align=True); row.prop(settings, "rot_y_min"); row.prop(settings, "rot_y_max")
        row = col.row(align=True); row.prop(settings, "rot_z_min"); row.prop(settings, "rot_z_max")
        row = col.row(align=True); row.prop(settings, "scale_min"); row.prop(settings, "scale_max")
        layout.separator()
        if context.mode == 'OBJECT': layout.operator("object.mouse_scatter", text="Start Scatter Mode", icon='BRUSH_DATA')
        else: layout.label(text="Switch to Object Mode to use Scatter Tool", icon='INFO')

# --- Registration ---
classes = (
    ScatterObjectEntry, MouseScatterSettings, OBJECT_OT_add_scatter_object_entry, OBJECT_OT_remove_scatter_object_entry,
    OBJECT_OT_move_scatter_object_entry, OBJECT_OT_add_selected_to_scatter_list, OBJECT_OT_clear_scatter_list,
    OBJECT_OT_prepare_scatter_instances, OBJECT_OT_mouse_scatter, VIEW3D_PT_mouse_scatter,
)

def register():
    global icons_dict # Declare intention to use the global variable
    icons_dict = bpy.utils.previews.new()
    script_dir = os.path.dirname(__file__)
    icon_path = os.path.join(script_dir, "plt.png")
    if os.path.exists(icon_path): icons_dict.load("plt_icon", icon_path, 'IMAGE')
    else: print(f"Mouse Scatter Tool Warning: Icon file 'plt.png' not found at {icon_path}")

    for cls in classes:
        try: bpy.utils.register_class(cls)
        except ValueError: pass
    bpy.types.Scene.mouse_scatter_settings = bpy.props.PointerProperty(type=MouseScatterSettings)

def unregister():
    global icons_dict # Declare intention to use the global variable

    for cls in reversed(classes):
        if hasattr(bpy.types, cls.__name__):
            try: bpy.utils.unregister_class(cls)
            except RuntimeError: pass

    if hasattr(bpy.types.Scene, 'mouse_scatter_settings'):
        try: del bpy.types.Scene.mouse_scatter_settings
        except (AttributeError, TypeError, KeyError, ReferenceError): pass

    if icons_dict:
        bpy.utils.previews.remove(icons_dict)
        icons_dict = None

if __name__ == "__main__":
    # This block is primarily for development (re-running the script in Blender)
    # It attempts to unregister first to ensure a clean state.
    if "bpy" in locals():
        # We access the *global* icons_dict here, no 'global' keyword needed
        if icons_dict:
            try: bpy.utils.previews.remove(icons_dict); icons_dict = None; print("Removed icon previews.")
            except Exception as e: print(f"Error removing icon previews: {e}")

        for cls_name in reversed([cls.__name__ for cls in classes]):
            if hasattr(bpy.types, cls_name):
                cls_in_bpy = getattr(bpy.types, cls_name)
                if cls_in_bpy.__module__ == __name__:
                    try: bpy.utils.unregister_class(cls_in_bpy); print(f"Unregistered: {cls_name}")
                    except Exception as e: print(f"Error unregistering {cls_name}: {e}")

        if hasattr(bpy.types.Scene, 'mouse_scatter_settings'):
            try: del bpy.types.Scene.mouse_scatter_settings; print("Unregistered: scene.mouse_scatter_settings")
            except Exception as e: print(f"Error deleting scene.mouse_scatter_settings: {e}")

    register()
    print("Mouse Scatter Tool (RC1_With_Icon_Fix) Registered/Re-registered")