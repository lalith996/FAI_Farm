(define (problem farm-small)
  (:domain farm)

  (:objects
    ;; Agents
    plough1 - plough_agent
    sow1 - sowing_agent
    water1 - watering_agent
    harvest1 - harvesting_agent
    drone1 - drone_agent

    ;; Cells (3x3 grid)
    c00 c01 c02
    c10 c11 c12
    c20 c21 c22 - cell

    ;; Crops
    wheat - crop
  )

  (:init
    ;; Initial cell states
    (unprepared c00)
    (unprepared c01)
    (unprepared c02)
    (unprepared c10)
    (unprepared c11)
    (unprepared c12)
    (unprepared c20)
    (unprepared c21)
    (unprepared c22)

    ;; Agent positions
    (at plough1 c00)
    (at sow1 c00)
    (at water1 c00)
    (at harvest1 c00)
    (at drone1 c00)

    ;; Agent capabilities
    (can_plough plough1)
    (can_sow sow1)
    (can_water water1)
    (can_harvest harvest1)
    (can_scout drone1)

    ;; Agent states
    (idle plough1)
    (idle sow1)
    (idle water1)
    (idle harvest1)
    (idle drone1)

    ;; Resources
    (has_tractor)
    (has_water_pump)

    ;; Adjacency (3x3 grid connectivity)
    ;; Row 0
    (adjacent c00 c01)
    (adjacent c01 c00)
    (adjacent c01 c02)
    (adjacent c02 c01)
    (adjacent c00 c10)
    (adjacent c10 c00)
    (adjacent c01 c11)
    (adjacent c11 c01)
    (adjacent c02 c12)
    (adjacent c12 c02)

    ;; Row 1
    (adjacent c10 c11)
    (adjacent c11 c10)
    (adjacent c11 c12)
    (adjacent c12 c11)
    (adjacent c10 c20)
    (adjacent c20 c10)
    (adjacent c11 c21)
    (adjacent c21 c11)
    (adjacent c12 c22)
    (adjacent c22 c12)

    ;; Row 2
    (adjacent c20 c21)
    (adjacent c21 c20)
    (adjacent c21 c22)
    (adjacent c22 c21)
  )

  (:goal
    (and
      ;; Goal: At least some cells ploughed, sown, and growing
      (ploughed c00)
      (sown c01)
      (growing c01)
      (well_watered c01)

      ;; Stretch goal: prepare multiple cells
      (ploughed c10)
      (sown c11)
    )
  )
)
