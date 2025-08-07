bl_info = {
    "name": "Physical Layout Tool (Preview)",
    "blender": (3, 0, 0), # Empfohlene Mindestversion für aktuelle API-Nutzung
    "category": "Object",
    "author": "Sasch (mit Unterstützung von OpenAI)", # Angepasst
    "description": "Combines Physics Rigid Body tools with advanced Cursor Scatter and Instancing capabilities.",
    "version": (1, 1, 0), # Versionsnummer erhöht für diesen Stand
    "location": "View3D > Sidebar > PhysicalTool Tab", # 
}

import bpy

# Importiere die Module deines Addons
# Stelle sicher, dass die Dateinamen exakt mit diesen Importen übereinstimmen

from . import physical_layout_tool
from . import physics_cursor_scatter

def register():
    # Registriere zuerst Module, die Properties definieren, auf die andere zugreifen
    
    physical_layout_tool.register()
    physics_cursor_scatter.register()
    
    print("Physical Layout Tool Combined: Registered successfully.")

def unregister():
    # Deregistriere in umgekehrter Reihenfolge der Registrierung für sauberes Entladen
    physics_cursor_scatter.unregister()
    physical_layout_tool.unregister()
    
    
    print("Physical Layout Tool Combined: Unregistered successfully.")

# if __name__ == "__main__":
#     # Dieser Block ist nützlich für direktes Testen des Addons im Texteditor,
#     # wird aber nicht ausgeführt, wenn Blender das Addon normal lädt.
#     # Es ist oft besser, das Addon über die Blender-Oberfläche zu (de-)installieren/neu zu laden.
#     pass
