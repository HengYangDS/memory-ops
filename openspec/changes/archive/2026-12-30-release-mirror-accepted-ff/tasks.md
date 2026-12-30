## 1. Declare the mirror

- [x] 1.1 `.ethos/release.toml`: the `[release]` table gains `mirror = "accepted_ff"`. Done when
      `ethos status` passes and the closeout that follows fast-forwards `main` to the accepted
      head.
      (2026-12-30: `ethos status` passes; the closeout advanced `dev` to `e4bc009`. The mirror's
      move of `main` is verified on the closeout after the archive commit.)
