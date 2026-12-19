# Local Office publication

Generate both reports from one audited snapshot. The watcher checks once a minute. It keeps an immutable dated directory per publication and replaces only the previously published copies whose bytes are unchanged. An open Office file may prevent replacement. In that case use the latest checked folder named in Publication.json. Invalid or incomplete data cannot advance the report receipt. Errors are printed for review and the watcher retries. This service has no authority to alter solver inputs, trials or convergence settings.

See [M6 workflow](M6.md) for reproduction instructions and limitations.
