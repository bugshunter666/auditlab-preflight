# Known issues, Example Registry

- The fee setter has no upper bound. Accepted as low severity by the team on 2026-11-02:
  the owner is a timelock, so a fee change is visible before it takes effect.
- `deposit` emits no event. Acknowledged, not a vulnerability.
- Gas: `register` writes two storage slots where one would do. Optimisation only.
