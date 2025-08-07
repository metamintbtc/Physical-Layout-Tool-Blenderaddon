bl_info = {
    "name": "Physical Layout Tool",
    "blender": (4, 4, 0),
    "category": "Object",
    "author": "EXEGET",
}

import bpy
import sys

# ---------- UNREGISTER SAFE ----------
# Ensures that the addon can be reloaded without errors by unregistering classes first
if "classes" in locals():
    for cls in classes:
        try:
            bpy.utils.unregister_class(cls)
        except Exception:
            pass # Ignore errors if class wasn't registered

# ---------- PROPERTY GROUP ----------
# Defines custom properties for the addon, accessible via context.scene.physical_tool_settings

class PhysicalToolSettings(bpy.types.PropertyGroup):
    mass: bpy.props.FloatProperty(
        name="Mass (kg)", 
        default=1.0, 
        min=0.001,
        description="Mass of the rigid body object"
    )
    collision_shape: bpy.props.EnumProperty(
        items=[
            ('CONVEX_HULL', "Convex Hull", "Approximates the mesh shape; good for performance and complex shapes"),
            ('MESH', "Mesh", "Uses the actual mesh data; more accurate but computationally expensive"),
            ('BOX', "Box", "Uses a bounding box as the collision shape"),
            ('SPHERE', "Sphere", "Uses a bounding sphere as the collision shape"),
        ],
        name="Collision Shape",
        default='CONVEX_HULL',
        description="Shape used for collision detection"
    )
    collision_margin: bpy.props.FloatProperty(
        name="Margin", 
        default=0.001,  # Changed from 0.04 based on user's original code
        min=0.0,
        description="Small gap around the collision shape to improve stability"
    )
    # New properties for instancing after bake
    use_instancing_after_bake: bpy.props.BoolProperty(
        name="Instance After Bake",
        description="Convert baked objects to use shared mesh data from a source object for playback performance",
        default=False
    )
    instance_source_for_bake: bpy.props.PointerProperty(
        name="Instance Source",
        type=bpy.types.Object,
        description="Object whose mesh data will be used by baked objects if 'Instance After Bake' is enabled. Must be a MESH object.",
        poll=lambda self, object: object.type == 'MESH' # Ensure only mesh objects can be selected
    )

# ---------- OPERATORS ----------

class OBJECT_OT_rigid_body_set(bpy.types.Operator):
    """Sets, modifies, or removes rigid body properties for selected mesh objects.
       Handles 'is_scatter_instance' custom property for conversion."""
    bl_idname = "object.rigid_body_set"
    bl_label = "Set Rigid Body"
    bl_options = {'REGISTER', 'UNDO'}

    mode: bpy.props.EnumProperty(
        items=[
            ('ACTIVE', "Active", "Object will be simulated and affected by physics"),
            ('PASSIVE', "Passive", "Object will affect others but is not moved by physics (static or animated)"),
            ('REMOVE', "Remove", "Remove rigid body properties and unmark scatter instances"),
        ],
        name="Mode",
        default='ACTIVE'
    )

    def execute(self, context):
        settings = context.scene.physical_tool_settings
        
        # Iterate over a copy of selected objects in case selection changes
        selected_objects_copy = context.selected_objects[:] 

        for obj in selected_objects_copy:
            if obj.type != 'MESH':
                continue

            # Store original active object to restore later if necessary
            original_active = context.view_layer.objects.active
            context.view_layer.objects.active = obj # Set current object active for bpy.ops

            if self.mode == 'REMOVE':
                if obj.get("is_scatter_instance"):
                    # If it's a scatter instance, just unmark it.
                    # No visual transform apply or rigid body removal needed.
                    if "is_scatter_instance" in obj:
                        del obj["is_scatter_instance"]
                    self.report({'INFO'}, f"Unmarked scatter instance: {obj.name}")
                    continue # Move to the next object
                
                # For regular objects, apply visual transform and remove rigid body
                if obj.rigid_body:
                    bpy.ops.object.visual_transform_apply()
                    bpy.ops.rigidbody.object_remove()
            
            else: # ACTIVE or PASSIVE mode
                if obj.get("is_scatter_instance"):
                    # Convert scatter instance to a real object before applying RB
                    self.report({'INFO'}, f"Converting scatter instance '{obj.name}' to real object.")
                    bpy.ops.object.make_single_user(object=True, obdata=True, material=True, animation=False)
                    if "is_scatter_instance" in obj: # Check again, as obj reference is the same
                        del obj["is_scatter_instance"]
                
                # Add or modify rigid body component
                if not obj.rigid_body:
                    bpy.ops.rigidbody.object_add()
                
                obj.rigid_body.type = self.mode
                obj.rigid_body.mass = settings.mass
                obj.rigid_body.collision_shape = settings.collision_shape
                obj.rigid_body.use_margin = True
                obj.rigid_body.collision_margin = settings.collision_margin
            
            # Restore original active object if it was changed and still exists
            if context.view_layer.objects.active != original_active and \
               original_active and original_active.name in context.scene.objects:
                context.view_layer.objects.active = original_active
                
        return {'FINISHED'}


class OBJECT_OT_bake_visual_transform(bpy.types.Operator):
    """Applies the visual transformation (e.g., from constraints or parenting) 
       to the object's data. Converts scatter instances to real objects first."""
    bl_idname = "object.bake_visual_transform"
    bl_label = "Bake Visual Transform"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        selected_objects_copy = context.selected_objects[:]
        original_active = context.view_layer.objects.active

        for obj in selected_objects_copy:
            if obj.type == 'MESH':
                context.view_layer.objects.active = obj # Set active for ops
                
                if obj.get("is_scatter_instance"):
                    self.report({'INFO'}, f"Converting scatter instance '{obj.name}' before baking transform.")
                    bpy.ops.object.make_single_user(object=True, obdata=True, material=True, animation=False)
                    if "is_scatter_instance" in obj: 
                        del obj["is_scatter_instance"]
                
                bpy.ops.object.visual_transform_apply()
        
        if original_active and original_active.name in context.scene.objects :
             context.view_layer.objects.active = original_active
        return {'FINISHED'}


class OBJECT_OT_bake_and_remove(bpy.types.Operator):
    """Bakes the visual transform and then removes the rigid body component.
       Converts scatter instances to real objects first."""
    bl_idname = "object.bake_and_remove"
    bl_label = "Bake & Remove Rigid"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        selected_objects_copy = context.selected_objects[:]
        original_active = context.view_layer.objects.active

        for obj in selected_objects_copy:
            if obj.type == 'MESH':
                context.view_layer.objects.active = obj # Set active for ops

                if obj.get("is_scatter_instance"):
                    self.report({'INFO'}, f"Converting scatter instance '{obj.name}' before baking and removing rigid body.")
                    bpy.ops.object.make_single_user(object=True, obdata=True, material=True, animation=False)
                    if "is_scatter_instance" in obj: 
                        del obj["is_scatter_instance"]
                
                # Apply visual transform regardless
                bpy.ops.object.visual_transform_apply()
                
                # Only remove rigid body if it exists
                if obj.rigid_body:
                    bpy.ops.rigidbody.object_remove()
                elif obj.get("is_scatter_instance") is None: # Check if it was converted or was always real
                     self.report({'INFO'}, f"Object '{obj.name}' had no rigid body to remove after baking transform.")

        if original_active and original_active.name in context.scene.objects :
             context.view_layer.objects.active = original_active
        return {'FINISHED'}


class OBJECT_OT_bake_rigidbody_simulation(bpy.types.Operator):
    """Bakes the entire rigid body simulation for the scene.
       Converts all 'is_scatter_instance' objects to real, active rigid bodies before baking.
       Optionally converts baked objects to use shared mesh data afterwards."""
    bl_idname = "object.bake_rigidbody_simulation"
    bl_label = "Bake Simulation (Scene)"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        settings = context.scene.physical_tool_settings
        
        # Preserve original selection and active object
        original_active = context.view_layer.objects.active
        original_selection_names = [o.name for o in context.selected_objects]

        objects_participating_in_bake = []

        self.report({'INFO'}, "Preparing objects for scene bake...")
        # --- Pre-Bake Preparation ---
        # Convert scatter instances to real objects and ensure they are active rigid bodies
        for obj in context.scene.objects: # Iterate all scene objects
            if obj.type != 'MESH': # Only consider mesh objects
                continue

            is_scatter = obj.get("is_scatter_instance") is True
            
            if is_scatter:
                self.report({'INFO'}, f"Converting scatter instance '{obj.name}' for baking.")
                context.view_layer.objects.active = obj # Set active for ops
                bpy.ops.object.make_single_user(object=True, obdata=True, material=True, animation=False)
                if "is_scatter_instance" in obj: # Re-check as obj reference is the same
                    del obj["is_scatter_instance"]

                # Ensure rigid body is set up as ACTIVE for simulation
                if not obj.rigid_body:
                    bpy.ops.rigidbody.object_add() # Operates on active obj
                
                obj.rigid_body.type = 'ACTIVE' # Ensure it's active for the bake
                obj.rigid_body.mass = settings.mass
                obj.rigid_body.collision_shape = settings.collision_shape
                obj.rigid_body.use_margin = True
                obj.rigid_body.collision_margin = settings.collision_margin
                objects_participating_in_bake.append(obj)
            elif obj.rigid_body: # Existing rigid body object
                objects_participating_in_bake.append(obj)
        
        if not objects_participating_in_bake:
            self.report({'WARNING'}, "No rigid body objects (or convertible scatter instances) found in the scene to bake.")
        else:
            self.report({'INFO'}, f"Starting bake for {len(objects_participating_in_bake)} objects...")
            # --- Perform the Bake ---
            bpy.ops.ptcache.bake_all(bake=True)
            self.report({'INFO'}, "Bake completed.")

            # --- Post-Bake Instancing (Optional) ---
            if settings.use_instancing_after_bake and settings.instance_source_for_bake:
                source_obj_for_instancing = settings.instance_source_for_bake
                if source_obj_for_instancing and source_obj_for_instancing.data: # Check if source and its data exist
                    source_mesh_data = source_obj_for_instancing.data
                    self.report({'INFO'}, f"Applying post-bake instancing using '{source_obj_for_instancing.name}' as source.")
                    
                    instanced_count = 0
                    for baked_obj in context.scene.objects: # Iterate through all objects again
                        # Check if the object was likely part of an active simulation and has baked animation
                        if baked_obj.rigid_body and \
                           baked_obj.rigid_body.type == 'ACTIVE' and \
                           baked_obj.animation_data and baked_obj.animation_data.action:
                            if baked_obj != source_obj_for_instancing: # Don't instance the source itself
                                if baked_obj.data != source_mesh_data: # Avoid redundant operation
                                    baked_obj.data = source_mesh_data
                                    instanced_count +=1
                    self.report({'INFO'}, f"Instanced {instanced_count} objects after baking.")
                else:
                    self.report({'WARNING'}, "Post-bake instancing enabled, but Instance Source is not set or invalid. Skipping.")
        
        # Restore original selection and active object
        bpy.ops.object.select_all(action='DESELECT')
        for name in original_selection_names:
            obj_to_select = context.scene.objects.get(name)
            if obj_to_select: 
                try:
                    obj_to_select.select_set(True)
                except RuntimeError: # Object might not be selectable (e.g. hidden)
                    pass 
        if original_active and original_active.name in context.scene.objects:
            context.view_layer.objects.active = original_active
        elif original_selection_names: # Fallback if original active is gone
            first_selected_obj = context.scene.objects.get(original_selection_names[0])
            if first_selected_obj: context.view_layer.objects.active = first_selected_obj
                
        return {'FINISHED'}


class OBJECT_OT_clear_selected_rigidbody_cache(bpy.types.Operator):
    """Clears the rigid body cache for selected objects."""
    bl_idname = "object.clear_selected_rigidbody_cache"
    bl_label = "Clear Selected Cache"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        selected_objects_copy = context.selected_objects[:]
        original_active = context.view_layer.objects.active

        for obj in selected_objects_copy:
            if obj.type == 'MESH' and obj.rigid_body:
                # To call ptcache.free_bake, we need to ensure the object is active
                # and provide a 3D View context override.
                context.view_layer.objects.active = obj
                
                # Find a 3D View area to use for context override
                found_3d_view = False
                for area in context.window.screen.areas:
                    if area.type == 'VIEW_3D':
                        override = context.copy()
                        override['area'] = area
                        # Try to find a valid region for the operator context
                        for region in area.regions:
                            if region.type == 'WINDOW': # Often the main region for ops
                                override['region'] = region
                                try:
                                    bpy.ops.ptcache.free_bake(override)
                                    self.report({'INFO'}, f"Cleared cache for {obj.name}")
                                    found_3d_view = True
                                except Exception as e:
                                    self.report({'WARNING'}, f"Could not clear cache for {obj.name} in region {region.type}: {e}")
                                break # Found a window region, try to free bake
                        if found_3d_view:
                            break # Cleared cache, move to next object or finish
                if not found_3d_view:
                     self.report({'WARNING'}, f"Could not find suitable 3D View context to clear cache for {obj.name}")
        
        if original_active and original_active.name in context.scene.objects :
             context.view_layer.objects.active = original_active
        return {'FINISHED'}

# ---------- UI PANEL ----------

class VIEW3D_PT_physical_layout_tool(bpy.types.Panel):
    bl_label = "Physical Layout Tool"
    bl_idname = "VIEW3D_PT_physical_layout_tool"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'PhysicalTool' # Tab name in the N-panel

    def draw(self, context):
        layout = self.layout
        settings = context.scene.physical_tool_settings # Access the PropertyGroup

        # Rigid Body Settings Section
        box_rb_settings = layout.box()
        box_rb_settings.label(text="Rigid Body Defaults:")
        box_rb_settings.prop(settings, "mass")
        box_rb_settings.prop(settings, "collision_shape")
        box_rb_settings.prop(settings, "collision_margin")

        layout.separator()

        # Apply Rigid Body Section
        box_apply_rb = layout.box()
        box_apply_rb.label(text="Manage Rigid Body (Selected):")
        
        # Using a row for better alignment of Set Active/Passive
        row = box_apply_rb.row(align=True)
        props_active = row.operator("object.rigid_body_set", text="Set Active")
        props_active.mode = 'ACTIVE'
        props_passive = row.operator("object.rigid_body_set", text="Set Passive")
        props_passive.mode = 'PASSIVE'
        
        # Remove Rigid on its own row or below
        props_remove = box_apply_rb.operator("object.rigid_body_set", text="Remove Rigid")
        props_remove.mode = 'REMOVE'

        layout.separator()

        # Utility Section
        box_utility = layout.box()
        box_utility.label(text="Utilities (Selected):")
        box_utility.operator("object.bake_visual_transform", text="Bake Visual Transform")
        box_utility.operator("object.bake_and_remove", text="Bake Transform & Remove Rigid")
        box_utility.operator("object.clear_selected_rigidbody_cache", text="Clear Selected Cache")
        
        layout.separator()
        
        box_scene_bake = layout.box()
        box_scene_bake.label(text="Scene Simulation:")
        box_scene_bake.operator("object.bake_rigidbody_simulation", text="Bake Simulation (Scene)")

        # Post-Bake Instancing Options (related to Scene Bake)
        row_instancing = box_scene_bake.row(align=True)
        icon = 'MOD_INSTANCE' if settings.use_instancing_after_bake else 'OBJECT_DATAMODE'
        row_instancing.prop(settings, "use_instancing_after_bake", text="", icon=icon, toggle=True) # Toggle for better UI
        row_instancing.label(text="Instance After Bake") # Label next to the icon/checkbox

        col_instance_source = box_scene_bake.column()
        col_instance_source.enabled = settings.use_instancing_after_bake # Enable only if checkbox is true
        col_instance_source.prop(settings, "instance_source_for_bake", text="Source Object")


# ---------- REGISTRATION ----------

classes = [
    PhysicalToolSettings,
    OBJECT_OT_rigid_body_set,
    OBJECT_OT_bake_visual_transform,
    OBJECT_OT_bake_and_remove,
    OBJECT_OT_bake_rigidbody_simulation,
    OBJECT_OT_clear_selected_rigidbody_cache,
    VIEW3D_PT_physical_layout_tool,
]

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    # Make settings available throughout the scene
    bpy.types.Scene.physical_tool_settings = bpy.props.PointerProperty(type=PhysicalToolSettings)

def unregister():
    for cls in reversed(classes): # Unregister in reverse order
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.physical_tool_settings # Remove the scene property

if __name__ == "__main__":
    # This allows the script to be run directly in Blender's text editor for testing
    # Unregister first in case of re-running the script
    try:
        unregister()
    except Exception:
        pass
    register()
