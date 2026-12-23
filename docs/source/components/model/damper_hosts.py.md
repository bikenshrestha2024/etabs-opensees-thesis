# Steel braces replaced by dampers

[Source](../../../../components/model/damper_hosts.py) · [Assembler](assembly.py.md) · [Damped runner](../nonlinear_time_history/damped_outrigger.py.md)

M2, M4 and M6 keep the source steel braces in their saved model because the dampers use the same bays. A fluid viscous damper has no static stiffness. Before 23 December 2026 the elastic stages kept these braces, so gravity, modal, ESM, MRSM and LTHA of a damped layout gave the results of the undamped one.

The assembler now leaves the replaced braces out of every elastic model. The list comes from the saved damper sizing review of the same model and configuration. Weight and mass stay on the nodes.

| M2 result | Braces kept (wrong) | Braces left out | Independent storey sweep |
|---|---:|---:|---:|
| ULS drift X | 0.735 % | 0.888 % | 0.888 % |
| ULS drift Y | 1.365 % | 1.773 % | 1.773 % |

- `damper_hosts="AUTO"` is the default of `build_complete_model`. A staged copy has no review beside it, so its caller passes the list from `hosts_for_case`.
- `KEEP` is for runners that install the dampers and remove the braces themselves.
- With no matching review the braces stay, a warning is printed and the build report shows the status. Save the sizing review first.
- Host removal is a modelling assumption that still needs engineering review.

LTHA on a damped layout has neither braces nor dampers. Use the damped runner to see the effect of the dampers.

For the storey 13 core trials with a cap at 25 where applicable, require 20 distinct replaced frames in M2 and M4 and 40 in M6. A missing or stale review previously left the original steel in place.
