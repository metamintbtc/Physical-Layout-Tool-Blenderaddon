Physical Layout Tool for Blender
Ein umfassendes Add-on für Blender, das die Erstellung komplexer physikalischer Szenen und Layouts vereinfacht. Es kombiniert ein fortschrittliches Mouse Scatter Tool zum intuitiven Platzieren von Objekten mit robusten Rigid Body Utilities zur Verwaltung, Simulation und Optimierung der Physik.
Dieses Toolset ist ideal für Szenen, in denen viele Objekte realistisch aufeinander fallen, sich stapeln oder verteilt werden sollen, wie z.B. Schutthaufen, Schätze, Kieselsteine in einer Landschaft oder Produkte in einem Regal.
Hauptfunktionen
1. Mouse Scatter Tool
Das Herzstück des Add-ons ermöglicht es dir, Objekte direkt mit der Maus in der Szene zu "malen".
Intuitives Platzieren: Platziere Objekte mit einem einfachen Klick oder halte die Maustaste gedrückt und ziehe sie, um im "Brush Mode" kontinuierlich zu streuen.
Objekt-Bibliothek: Verwalte eine Liste von Quellobjekten. Das Werkzeug wählt bei jeder Platzierung zufällig ein Objekt aus dieser Liste aus.
Performance-Modus: Nutze die Option "Use Instancing", um Tausende von Objekten als leichtgewichtige Instanzen zu platzieren. Diese können später mit einem Klick in vollwertige Physik-Objekte umgewandelt werden.
Zufällige Transformation: Füge natürliche Variationen hinzu, indem du Skalierung, Rotation (X, Y, Z) und den Höhenversatz für jedes platzierte Objekt zufällig anpasst.
Intelligente Platzierung:
Stacking: Objekte können auf bereits platzierten Objekten gestapelt werden.
Überlappungsprävention: Verhindert, dass neue Objekte bereits vorhandene schneiden, um ein sauberes Ausgangslayout zu gewährleisten.
Flexible Raycast-Modi: Platziere Objekte auf einer imaginären Ebene, auf der sichtbaren Oberfläche jeglicher Geometrie oder auf einem spezifisch definierten "Boden"-Objekt.
2. Physical Layout Tool (Rigid Body Management)
Dieses Panel bietet eine zentrale Steuerung für die gesamte Rigid-Body-Simulation.
Schnelle Einrichtung: Weise ausgewählten Objekten mit einem Klick den Status Active (beweglich) oder Passive (statisch) zu oder entferne die Physik-Eigenschaften.
Szenenweites Baking:
Bereite die gesamte Szene mit einem einzigen Klick für das Baking vor.
Das Tool konvertiert automatisch alle zuvor gestreuten Instanzen in physikfähige Objekte.
Post-Bake-Optimierung: Nach dem Baking kann die Option "Instance After Bake" die Mesh-Daten aller simulierten Objekte mit einem Quellobjekt verknüpfen. Dies reduziert den Speicherverbrauch drastisch und verbessert die Wiedergabeleistung in Szenen mit vielen identischen Objekten.
Utilities: Zusätzliche Werkzeuge zum Anwenden der visuellen Transformation ("Bake Visual Transform") und zum Leeren des Rigid-Body-Caches für ausgewählte Objekte.
Installation
Lade das Add-on als .zip-Datei herunter (klicke auf den grünen "Code"-Button auf GitHub und wähle "Download ZIP").
Öffne Blender und gehe zu Edit > Preferences > Add-ons.
Klicke auf Install... und wähle die heruntergeladene .zip-Datei aus.
Aktiviere das Add-on, indem du das Kästchen neben "Physical Layout Tool (Preview)" anklickst.
Das Add-on erscheint im 3D-Viewport in der Seitenleiste (drücke N), unter dem Tab PhysicalTool.
Typischer Workflow
Hier ist ein Schritt-für-Schritt-Beispiel, wie man das Add-on verwendet:
Setup: Öffne die Seitenleiste (N-Taste) im 3D-Viewport und klicke auf den Tab PhysicalTool.
Scatter-Liste füllen:
Wähle im Viewport die Objekte aus, die du streuen möchtest (z.B. verschiedene Felsen, Münzen, etc.).
Klicke im Mouse Scatter Tool-Panel auf Add Selected from Viewport.
Scatter-Einstellungen konfigurieren:
Passe die Zufallswerte für Rotation und Skalierung an.
Aktiviere Use Instancing für eine bessere Performance bei vielen Objekten.
Wähle einen Raycast Mode. From View (Raycast) ist oft eine gute Allzweck-Wahl.
Aktiviere optional Prevent Overlap.
Objekte streuen:
Klicke auf Start Scatter Mode. Dein Mauszeiger wird zu einem Kreuz.
Klicke (oder klicke und ziehe), um Objekte in deiner Szene zu platzieren.
Drücke ESC, um den Scatter-Modus zu beenden.
Simulation vorbereiten:
Wenn du Use Instancing verwendet hast: Klicke im Mouse Scatter Tool-Panel auf Prepare Instances for Physics. Dadurch werden alle leichten Instanzen in echte Objekte mit Rigid-Body-Eigenschaften umgewandelt.
Wenn du Use Instancing nicht verwendet hast: Deine Objekte sind bereits bereit für die Physik.
Passive Objekte definieren: Wähle deinen Boden, Wände oder andere statische Kollisionsobjekte aus. Klicke im Physical Layout Tool-Panel auf Set Passive.
Simulation backen:
Gehe zum Physical Layout Tool-Panel.
Optional (für Performance): Aktiviere Instance After Bake und wähle im Pipetten-Tool eines deiner Original-Assets als Source Object aus.
Klicke auf Bake Simulation (Scene). Das Add-on berechnet die gesamte Physik-Interaktion und speichert die Animation.
Fertig! Spiele deine Animation ab, um das Ergebnis zu sehen. Dank der "Instance After Bake"-Option sollte die Wiedergabe auch bei vielen Objekten flüssig sein.
Panel-Übersicht
Mouse Scatter Tool
Raycast Mode: Bestimmt, wo Objekte platziert werden.
Ground Mesh: Definiert das Zielobjekt für den 'To Ground Object'-Modus.
Brush Mode: Aktiviert das Streuen durch Ziehen der Maus.
Use Instancing: Platziert leichtgewichtige Instanzen anstelle von vollständigen Kopien.
Prepare Instances for Physics: Konvertiert Instanzen in Objekte mit Physik.
Objects to Scatter: Liste der zu streuenden Quellobjekte.
Randomization & Placement:
Use Scatter on Scatters: Erlaubt das Stapeln von Objekten.
Prevent Overlap: Verhindert Überschneidungen.
Height/Rot/Scale: Regler zur Einstellung der zufälligen Transformationen.
Start Scatter Mode: Startet den interaktiven Platzierungsmodus.
Physical Layout Tool
Rigid Body Defaults: Standardwerte (Masse, Kollisionsform) für neu erstellte Physik-Objekte.
Manage Rigid Body (Selected):
Set Active: Macht ausgewählte Objekte zu beweglichen Physik-Objekten.
Set Passive: Macht ausgewählte Objekte zu statischen Kollisionsobjekten.
Remove Rigid: Entfernt die Physik-Eigenschaften.
Utilities (Selected): Werkzeuge für ausgewählte Objekte, z.B. zum Backen der Transformation.
Scene Simulation:
Bake Simulation (Scene): Startet den Baking-Prozess für die gesamte Szene.
Instance After Bake: Aktiviert die Performance-Optimierung nach dem Backen.
Source Object: Das Objekt, dessen Mesh-Daten nach dem Backen für alle Instanzen verwendet werden sollen.
