# Behavioral Memory Lab

A bounded experimental heuristic store: observe a reviewed work correction, nominate only a whitelisted heuristic, evaluate against authored decision fixtures, promote only when its gate passes, retain rollback, and exclude owned-time render output. This mechanism changes external guidance, not model weights.

`python memory_cli.py demo` runs an entirely synthetic local example. Use an explicit `--state` path for a real instance; no accumulated state is shipped. `live-probe`, `dream` and `native_probe.py` are optional model adapters requiring a separate operator grant and provisioned route. Bootstrap, doctor and offline tests never call those routes. The adapter's reference model/provider is a compatibility example, not a configured default model or an efficacy claim.
