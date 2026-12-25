# Richmond Coliseum reference scene

A procedural Blender 5.2.2 model of the Richmond Coliseum (601 East Leigh Street, Richmond, Virginia). Our tool must reproduce its geometry, statistics and renders.

**This is not a survey.** The plan comes from public map data. Every height, thickness and colour is an estimate from published photographs; no drawings were found.

About the building: architect Vincent G. Kling and Associates; opened August 1971; closed since 2019 and still standing in December 2026, with demolition expected to finish by December 2027 [1][2].

## Files

- `build.py`: builds, measures, exports and renders the scene. All dimensions are named parameters at the top.
- `check_glb.py`: re-imports the `.glb` in a clean Blender and compares it with `stats.json`.
- `reference/`: four 1280x720 renders, `stats.json`, `richmond-coliseum.glb`, `glb_check.json`.

## Rebuild

Run from this folder, with `blender` being Blender 5.2.2:

```
blender --background --factory-startup -t 2 --python build.py -- --stats --glb
blender --background --factory-startup -t 2 --python-exit-code 1 --python check_glb.py
```

Useful options: `--render none`, `--render aerial,bay_closeup`, `--samples 32`, `--out DIR`, `--device cpu`, and `--view NAME=AZ,DIST,Z,PITCH,LENS` for an extra camera when comparing with a photo.

Two runs on the same machine gave an identical `stats.json`, including a SHA-256 hash of every mesh. Render pixels differed by at most 2 of 255 levels, so compare images with a tolerance. The saved renders used an OptiX GPU; CPU output was not compared.

## Scene

- Metres, +Z up, origin at the arena centre on the upper plaza, +Y north. The short axis points 52.6 degrees from +X.
- 479 mesh objects sharing 80 meshes: 285,992 triangles, of which the arena is 293 objects and 64,196 triangles.
- Every mesh is closed: 0 non-manifold edges, consistent normals. A mesh may hold several overlapping closed shells, so its volume is the sum of the shells, not of their union.
- Cameras: `street_hero`, `aerial`, `front_elevation` (orthographic), `bay_closeup`. Light: one sun and a sky without a sun disc.

## Dimensions

| Item | Value (m) | Basis |
|---|---|---|
| Number of bays | 32 | Sourced: sides of the mapped outline [3]; agrees with the fins in photos |
| Overhanging band, diameter | 109.4 | Sourced: mapped outline [3] |
| Lower skirt eave, long x short axis | 128.2 x 112.0 | Sourced: ellipse fitted to the mapped roof outline [4][5], RMS error 0.31 |
| Orientation, planters, streets, neighbour footprints | see `build.py` | Sourced: OpenStreetMap, simplified |
| Buttress front to front, long axis | about 129 | Derived from the skirt plus an estimated 0.4 projection |
| Roof edge diameter | 100 | Estimated [6][7] |
| Crown ring diameter | 21 | Estimated [7][8][9] |
| Top of crown ring | 37.4 | Estimated; three aerial photos gave 35.5 to 38.6 |
| Roof fins, top | 28.0 | Estimated [6][10] |
| Band, bottom to top | 18.35 to 21.1 | Estimated [6][10] |
| Skirt top / eave at short axis / eave at long axis | 13.0 / 7.6 / 3.8 | Estimated [6][10][11] |
| Buttress thickness | 1.05 | Estimated [12] |
| Metal seam spacing | 0.70 | Estimated [12] |
| Glass set back from eave | 3.6 | Estimated [12] |
| Plaza steps | 5 x 0.15 | Estimated [6] |
| Neighbour heights | 14 to 55 | Estimated from mapped floor counts or by eye |

Expect about 1 m of error on arena heights and up to 2 m at the crown. The estimates come from fitting simple camera models to a few points per photo, scaled by the mapped diameter.

## Known differences from the real building

- Brick, pavers and metal are flat colours: no bricks, joints, stains, rust or bleached panels. Colours were matched by eye.
- Roof colour is a compromise: dark brown in the older aerial [7], orange-brown in later ones.
- The dome profile between edge and crown is a guess, built from five flat facets per bay.
- The skirt is an exact ellipse; mapped bays differ from it by up to 0.8 m. Its slope is one linear rule.
- Behind the glass is only a dark drum. There are no seats, concourse arches or event level, and the glass is opaque.
- Walls and doors under the low eaves are simplified; recent photos show boarded panels there.
- Missing: soffit downlights, roof floodlights, box planters, flagpoles, fences, the Clay Street truck tunnel, the 5th Street walkway, door handles and rails, and all signs.
- The entrance canopy is three equal trays with an estimated depth.
- The site is flat apart from the plaza steps. In reality Leigh Street runs below its cross streets.
- Neighbours are boxes with window bands, trees are generic, and tree positions are mostly random (fixed seed).

## Correction rounds

1. Hero camera was inside a neighbour and trees were spiky; fixed both. Seams changed from fanned to parallel with clipped ends, brick columns raised, crown enlarged, metal and brick colours warmed.
2. Rendered from four estimated photo viewpoints: proportions agreed closely. Ended the canopies beside the outer buttresses, extended the ground to the horizon.
3. Checked a single bay against a close photo [12]: fold lines and seams agreed. Reduced brick saturation, reframed the hero.
4. Darkened the roof, moved the elevation camera out of a tree, removed metadata from the PNGs.

## Milestones for our tool, easiest first

1. **Boxes, transforms, collections, materials, cameras**: `Neighbours`, spandrels, mullions.
2. **Extrude a convex polygon**: `Outrigger`, plaza stripes, steps.
3. **Shared meshes and radial array**: 32 bays from one mesh; 9 skirt and 8 buttress shapes placed by symmetry.
4. **Extrude a concave polygon with correct triangulation**: `Buttress`, `Fin`, `Plaza_Upper`, `Ground`.
5. **Revolve a profile, including poles**: `Planter`, `Core_Drum`, `Monitor_Drum`.
6. **Loft along a folded path with mitred joints, clipping seams at slanted sides**: `Roof_Sector`, `Upper_Tier`, `Skirt`.
7. **Inset a face and push it down**: `Canopy`.
8. **Bevel by edge angle, one and two segments**: `Fin`, `Monitor_Post`, `Bollard`.
9. **Icosphere, seeded noise, smooth shading**: `Tree`, `Shrub`. Matching the hashes also needs Python's random generator.
10. **Boolean difference**: `Buttress_0_Passage`, the walk-through under the canopy.
11. **Statistics and glTF round trip**: match `stats.json`, then pass `check_glb.py`.
12. **Path-traced render with physical sky, soft sun, AgX and denoising**: match the four renders.

## Sources

Site geometry: © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright). Photos were only viewed; none are stored or used as textures.

1. [Wikipedia: Richmond Coliseum](https://en.wikipedia.org/wiki/Richmond_Coliseum) and [Architecture Richmond](https://architecturerichmond.com/inventory/richmond-coliseum/)
2. [Virginia Business: demolition set for late 2027](https://virginiabusiness.com/richmond-coliseum-demolition-set-for-late-2027/)
3. [OpenStreetMap way 321367756](https://www.openstreetmap.org/way/321367756) (arena outline)
4. [Way 321367920](https://www.openstreetmap.org/way/321367920) (lower roof, south and east)
5. [Way 321367921](https://www.openstreetmap.org/way/321367921) (lower roof, north and west)
6. [Virginia Mercury: photo from the south-west plaza](https://virginiamercury.com/wp-content/uploads/2019/08/stoney-colisem-2.jpg)
7. [Richmond Times-Dispatch: aerial from the south-east](https://bloximages.newyork1.vip.townnews.com/richmond.com/content/tncms/assets/v3/editorial/f/77/f77fe256-631d-58b9-8385-d3be72c889ef/51093430988d9.image.jpg)
8. [Richmond BizSense: aerial from the south-west](https://richmondbizsense.com/wp-content/uploads/2017/06/coliseum-aerial1-768x488.jpg)
9. [WRIC: aerial from the south-east](https://www.wric.com/wp-content/uploads/sites/74/2022/11/coliseum.jpg?w=900)
10. [Richmond Times-Dispatch: front view](https://bloximages.newyork1.vip.townnews.com/richmond.com/content/tncms/assets/v3/editorial/b/95/b95bb291-088d-561a-9616-16c0bfb34595/5952cd7d1120b.image.jpg)
11. [VPM: photo from the 7th Street side](https://assets.vpm.org/dims4/default/af71963/2147483647/strip/true/crop/1700x1047+0+42/resize/1760x1084!/quality/90/?url=https:%2F%2Fk1-prod-vpm.s3.us-east-2.amazonaws.com%2Fbrightspot%2Ff0%2Fe1%2F0210d41f4416817ef74ba03fa249%2Fcoliseum231.jpg)
12. [RetroSeasons: close view of the bays](https://i1.wp.com/www.retroseasons.com/retroimages/stadium-virginia-Richmond-Coliseum-photo.jpg)
