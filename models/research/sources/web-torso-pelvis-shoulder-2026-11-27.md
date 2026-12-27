# Web sources: torso, pelvis, shoulder, curvature (read 2026-11-27)

Quotes are short and verbatim. "Summary" marks text that a fetch could only paraphrase. Ids are used in `docs/methods/*.md`.

## T3 / T4: Tuts+, "Female Character Modeling in Blender", Parts 3 and 4
https://design.tutsplus.com/tutorials/female-character-modeling-in-blender-part-3--cms-20358
https://design.tutsplus.com/tutorials/female-character-modeling-in-blender-part-4--cms-20547

- Part 3, torso: "Keep the number of vertices for the cylinder at 8." "select one half of the Cylinder … Face Delete". "Also Delete the cylinder's bottom and top cap faces." Then the Mirror modifier. Rings come from Subdivide; the vertices are arranged against the front and side references.
- Part 4, joining: "count the border vertices so we will have an equal and parallel connection."
- Part 4, shoulder (summary): subdivide the ring around the shoulder, make the outer faces round, extrude them outward "a bit to form the shoulder's shape", subdivide the border until it equals the arm border, add a supporting loop around the upper arm, then merge the corresponding vertices.
- Part 4, buttocks (summary): extrude six hip faces and scale them down.

## N: Tuts+, "Creating a Low Poly Ninja Game Character Using Blender, Part 1"
https://design.tutsplus.com/tutorials/creating-a-low-poly-ninja-game-character-using-blender-part-1--cg-16132

- The body is extruded up from the leg (8-vertex cylinder, Mirror with Clipping). The pelvis is not a named part.
- Step 15: in side view, scale the loop on Y and pull the back vertices out. Step 17: smooth the side-view loops so the body is not "cubic".
- Step 18: a loop cut between the two top loops, then one vertex is deleted: "the position from which we will extrude the arm."
- Step 25: in top view, pull the three back vertices of the shoulder back, then the three front ones, and scale the shoulder loop on Y.

## HM: Tuts+, "Create a Classic He-Man Action Figure Using Maya", Part 3
https://design.tutsplus.com/tutorials/create-a-classic-he-man-action-figure-using-maya-part-3--cg-22739

- Step 5: "Extrude the border edge loop two times" and arrange it "according to the deltoid muscle shape" in front and side views.
- The arm cylinder (8 sides) starts "just beneath the deltoids" (summary).

## MC: Tuts+, "Creating a Magnum Mecha Character in Maya", Part 2
https://design.tutsplus.com/tutorials/creating-a-magnum-mecha-character-in-maya-part-2--cms-29757

- **The pelvis is its own mesh.** It starts from a polygon sphere with 8 axis subdivisions and 6 height subdivisions. Steps: "Select and delete the half part of the mesh"; mirror it as an instance; delete edges at the bottom; reshape against the front and side references; extrude six faces and delete them, which opens the leg holes; make it round.
- After that (summary): combine both halves, then merge the centre vertices.

## BA1: Blender Artists, "connecting chest and legs" (thread 534177)
https://blenderartists.org/t/connecting-chest-and-legs/534177

- kazinger: "Try to get the vertex count to match top and bottom."
- kastoria: "the legs connect to the body at about a 45 degree angle running from the crotch to about the iliac crest."
- kastoria: the hip bands are "wider toward the outside of the leg and smaller toward the inside".
- kastoria: "the butt muscles merge smoothly into the legs like the deltoids merge into the arm."
- kastoria: a "hard, flat crease where that perfectly horizontal line is at the top of the leg" pinches when the leg moves.

## BA2: Blender Artists, "How to make the arms" (thread 550058)
https://blenderartists.org/t/how-to-make-the-arms/550058

- scttr: "Select the 6 vertices at the shoulder, 'e' to extrude, 's' to scale". Then inset toward the centre, then "'e' to extrude out from the torso". Use "enough loops (typically 3) around joints".
- ridix: "What you need is a loop around the arm." Erase an arm-area face, loop select the open edge, extrude, "scale it down to arm size".

## K: Katsbits, "Red Ninja Cubie – Meshing & Modelling"
https://katsbits.com/site/?p=1954

- "The first section to define is the _shoulder_ and _hip_, an intermediary 'buffer' between limbs and torso." Inset until the region is about a third of the body's depth, then extrude once into "a shallow stepped protrusion".
- Limbs are "rarely constructed with their arms and legs flat against, too close to, the body."

## AS: Anatomy Standard, "Neutral spine"
https://www.anatomystandard.com/biomechanics/spine/neutral-spine.html

A 3D model of an adult man in standing neutral position. The values are from the page text; its figure captions disagree in places, noted below.
- C2–C7 cervical lordosis 17.7°.
- Thoracic kyphosis "30.7° and 47.0°" for Th1–Th12 and Th4–Th12 in the text. The captions give them the other way round. Th1–Th12 must be the larger angle, because it spans more vertebrae, so this repo uses **Th1–Th12 = 47.0°**.
- L1–S1 lumbar lordosis 55.3°, within a range of 36° (Endo 2014) to 63.5° (Legaye 2008).
- Sacral slope 38.8°, pelvic tilt 14.0°, pelvic incidence 52.7°.
- C7–S1 SVA 10.0 mm. The caption says 9.2 mm.

## Drawing references (search summaries, pages not opened)
- Michael Hampton, *Figure Drawing: Design and Invention*: the pelvis tilts opposite to the rib cage, and the head sits out over the rib cage because the neck angles forward.
- Proko, "The Bean": the rib cage curve stops around the 10th rib and swings back up to the sternum.

## Not read
- Polycount wiki ShoulderTopology and Limb Topology. The archive.org fetch was blocked by the session's safety classifier, so the pages were not read.
