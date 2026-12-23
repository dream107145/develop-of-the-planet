# Asset production, animation and client performance V3
## 1. Art direction
Realistic original modern 2.5D planetary terrain, modern 3D buildings, visible development, no individual human objects. Dark navy/charcoal UI, ivory typography, restrained teal active states, amber disputed or warnings, red hostile only where label/pattern repeats meaning. Distinct national fictional flags, original geography. Shared meshes and atlases, assets never determine economic/combat outcome.

## 2. Asset packages per building
For every building ID in 19 produce original GLB source, preview PNG, icon PNG (transparent), original source/project file if available, manifest. One building may span 1–4 plot footprints; 100×100 presentation meters per nominal plot (schematic map compression, not actual national geography); scale meshes to fit assigned plot; Godot world unit = one presentation meter. Use center-bottom pivot, upright Y, forward +Z after import normalization, no negative scale, correct normals, sensible collision AABB or convex proxy, path connection markers and roof clearance. No text baked into materials except original subtle signage; UI labels localized separately. Material channels: base color sRGB, normal/roughness/metal/occlusion linear; glTF packed ORM where appropriate; no copyrighted logos, provenance documented.
Required names:
- bld_{id}_site.glb (cleared plot, barricades/terrain footprint)
- bld_{id}_foundation.glb (foundation/pads)
- bld_{id}_frame.glb (structural frames + crane/scaffold where appropriate)
- bld_{id}_enclosure.glb (partial exterior)
- bld_{id}_completed_lod0.glb, lod1, lod2; include silhouette/icon proxy
- Optional damage mesh overlay, repair overlay, night/emissive material variant. Reuse construction modules/scaffolds per category; do not multiply unique meshes unnecessarily.
Each manifest lists grid dimensions/shape, pivot, AABB, LOD geometry counts, texture sizes, materials, collision proxy, animation IDs, state mapping, version, content source/license. Model names correspond to IDs not localized display names.

## 3. Construction progress visualization
| Committed progress | Scene |
|---:|---|
| 0–<15% | site cleared, layout, construction props |
| 15–<35% | foundation and early structural elements |
| 35–<65% | frame/scaffolding, crane/equipment loop |
| 65–<100% | partially enclosed facade and roof, finishing props |
| 100% | completed model; no construction props |
Progress driven solely by funded simulation and server revision, never client animation time. If paused, show paused state and static props. If cancelled, show restored empty plot after server confirmation; consumed resources/cost not magically restored. Repair reuses appropriate partial overlays, progress explicit. Buildings can be completed but inactive or damaged: condition and utilization control mesh overlay/animation/emissive visibility. Do not visually imply production when unfunded.

## 4. Animation requirements
- Common construction prop kit: crane rotation / lifting loop (cosmetic), scaffold, foundation, construction equipment silhouettes, material stacks. No people.
- Agriculture: subtle crop variation, tiny equipment/irrigation motion. Industry: conveyor, bay lights, small steam/smoke where emitting and operational. Energy: turbine rotation, reservoir water flow, cooling-tower water vapor on nuclear power station only when active; no realistic reactor engineering detail.
- Transport: simplified train, cargo vehicle, crane and ship loops; movement and service are visual interpolations, not actual economic transfers.
- Research/education/hotel: ventilation, window lighting, fountain or facade effects; avoid exaggerated effects.
- Military formations (22): one representative group mesh or instanced small group, icon/faction marker, idle/move/repair/inactive states; no individual personnel. Standard clips idle, move, deploy, repair where relevant; domain movement visual only. Non-graphic contested/disputed feedback via progress bars and markers.
- FX pooling: smoke/steam via separate inexpensive particle/material instance, emission rate based on utilization; disabled at far LOD, pause or reduced-motion setting. 2–6 s repeating loops as art targets (not simulation timing); avoid unpredictable animation resetting world state. No live geometry editing required per tick.

## 5. Performance target per asset (initial budgets, validate devices)
| Class | LOD0 triangles | LOD1 | LOD2 | Texture |
|---|---:|---:|---:|---|
| Small building (1 plot) | 2,000–8,000 | ≤3,000 | ≤500 | 512–1,024 atlas |
| Medium (2 plots) | 6,000–15,000 | ≤6,000 | ≤1,000 | 1,024 atlas |
| Large facility (3–4 plots) | 10,000–25,000 | ≤10,000 | ≤2,000 | up to 2,048 desktop, ≤1,024 mobile variants |
| Representative military group | 2,000–8,000 | ≤3,000 | ≤500 | 512–1,024 shared atlas |
| Map icon / billboard | quad/instance | same | same | atlas |
These are starting budgets not verified renderer performance. PBR simple materials, 1–3 shared materials per object, avoid expensive transparency, shadow impostors at far distance, compressed texture formats appropriate for export, no per-building dynamic lights. Contextual mobile low settings: reduce visible model radius, LOD distance, water/shadows/particles, terrain texture resolution; retain political labels and controls.
Use sector/chunk streaming; frustum culling; distance LOD with hysteresis; group repeated assets with instancing or MultiMesh; simplify terrain and use far 2D land/region overlays. Never display all 1,000 countries' detailed buildings at once. Select only relevant region data. On very low settings use icons and baked sprites (generated from original models) but same simulation features. Initial test budgets: map UI playable at stable 30 fps target on Android 9 representative hardware, 60 fps desktop target, measure frame time and actual memory; no promised compatibility until tested.

## 6. Asset generator prompt template (Meshy or other original generator)
Create one realistic modern strategy-game building or formation object: [CATALOG NAME and VISUAL DESCRIPTION]. Full object, clean readable silhouette from elevated isometric camera, proportional geometry placed on [FOOTPRINT] original map plot, natural modern materials, restrained colors, no background geometry, no floating label, no real brand/logo, no individual human models. Produce original game-ready low-detail and medium-detail mesh, PBR material maps, clean pivot and UVs. Construction variant: [site/foundation/frame/enclosure/completed], consistent footprint and architecture. Operational motion requirement: [catalog animation]; separate moving submesh if needed, do not simulate motion in geometry. Export GLB/glTF with texture/material metadata after manual QA.
AI generated art requires manual inspection for mesh topology, export scale/orientation, collision, rig/animation support, license/provenance, and device rendering. The package includes specifications and prompts, not generated meshes.

## 7. Cross-platform direction
One server and canonical command/state model; Godot 4 GDScript shared client, separate responsive presentation, target Web/Desktop/Android/iOS. Conservative Compatibility rendering profile assumed for common baseline; check supported export versions against actual official docs at implementation. Web-specific browser cache/loading, touch vs mouse, resume and WebSocket reconnect; mobile landscape map and portrait management views as appropriate. No platform can gain lower server command cooldown or increased paid automation. Native mobile builds/test hardware, iOS signing/toolchain, browser graphics support and performance are unverified release gates. Desktop-first prototype but Web and mobile visual budgets enforced from first playable map.
