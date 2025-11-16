(define (domain farm)
  (:requirements :strips :typing :negative-preconditions)

  (:types
    agent cell crop - object
    plough_agent sowing_agent watering_agent harvesting_agent drone_agent - agent
  )

  (:predicates
    ;; Cell states
    (unprepared ?c - cell)
    (ploughed ?c - cell)
    (sown ?c - cell)
    (growing ?c - cell)
    (needs_water ?c - cell)
    (diseased ?c - cell)
    (ready_to_harvest ?c - cell)
    (harvested ?c - cell)

    ;; Cell properties
    (has_crop ?c - cell ?crop - crop)
    (well_watered ?c - cell)
    (healthy ?c - cell)

    ;; Agent states
    (at ?a - agent ?c - cell)
    (idle ?a - agent)
    (busy ?a - agent)

    ;; Agent capabilities
    (can_plough ?a - agent)
    (can_sow ?a - agent)
    (can_water ?a - agent)
    (can_harvest ?a - agent)
    (can_scout ?a - agent)
    (can_treat ?a - agent)

    ;; Adjacency
    (adjacent ?c1 - cell ?c2 - cell)

    ;; Resources
    (has_tractor)
    (has_water_pump)
  )

  ;; Move agent to adjacent cell
  (:action move
    :parameters (?a - agent ?from - cell ?to - cell)
    :precondition (and
      (at ?a ?from)
      (adjacent ?from ?to)
    )
    :effect (and
      (not (at ?a ?from))
      (at ?a ?to)
    )
  )

  ;; Plough unprepared land
  (:action plough
    :parameters (?a - plough_agent ?c - cell)
    :precondition (and
      (at ?a ?c)
      (can_plough ?a)
      (unprepared ?c)
      (has_tractor)
    )
    :effect (and
      (not (unprepared ?c))
      (ploughed ?c)
    )
  )

  ;; Sow seeds in ploughed land
  (:action sow
    :parameters (?a - sowing_agent ?c - cell ?crop - crop)
    :precondition (and
      (at ?a ?c)
      (can_sow ?a)
      (ploughed ?c)
    )
    :effect (and
      (not (ploughed ?c))
      (sown ?c)
      (has_crop ?c ?crop)
      (growing ?c)
    )
  )

  ;; Water crops
  (:action water
    :parameters (?a - watering_agent ?c - cell)
    :precondition (and
      (at ?a ?c)
      (can_water ?a)
      (or (sown ?c) (growing ?c) (needs_water ?c))
      (has_water_pump)
    )
    :effect (and
      (well_watered ?c)
      (when (needs_water ?c)
        (and
          (not (needs_water ?c))
          (growing ?c)
        )
      )
    )
  )

  ;; Treat diseased crops
  (:action treat_disease
    :parameters (?a - agent ?c - cell)
    :precondition (and
      (at ?a ?c)
      (can_treat ?a)
      (diseased ?c)
    )
    :effect (and
      (not (diseased ?c))
      (healthy ?c)
      (growing ?c)
    )
  )

  ;; Harvest ready crops
  (:action harvest
    :parameters (?a - harvesting_agent ?c - cell)
    :precondition (and
      (at ?a ?c)
      (can_harvest ?a)
      (ready_to_harvest ?c)
      (has_tractor)
    )
    :effect (and
      (not (ready_to_harvest ?c))
      (harvested ?c)
    )
  )

  ;; Scout for diseases
  (:action scout
    :parameters (?a - drone_agent ?c - cell)
    :precondition (and
      (at ?a ?c)
      (can_scout ?a)
      (growing ?c)
    )
    :effect (and
      ;; Scouting reveals information (simplified)
      (when (diseased ?c)
        (diseased ?c)  ;; Makes disease known
      )
    )
  )

  ;; Wait action for synchronization
  (:action wait
    :parameters (?a - agent)
    :precondition (idle ?a)
    :effect (idle ?a)
  )
)
