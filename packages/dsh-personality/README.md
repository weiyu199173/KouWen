# 叩问人格 · official Harness profile integration

This independent candidate targets exactly DSH 0.4.0-alpha.2 and the
corresponding Schemastery 3.20.2-alpha.4. It is not enabled in the existing
ordinary package or automatically installed.

The original DSH Settings page owns an additional **叩问人格** section. The
four explicit settings are identity enabled, assistant display name, preferred
form of address (optional), and response style. Save uses the official
ConfigForms revision check and ConfigEditor profile persistence. An empty
address means no personal address preference; disabling the section restores
unmodified model prompt behavior for new KouWen requests. Preferences take
effect for the next admitted request, not a request already in flight.

When the existing ordinary carrier admits an exact current Agent, it may bind
the private local service:

```js
// The carrier supplies its own verified-current predicate, never a model,
// UI field or ID string accepted in place of the actual owner and Agent.
const dispose = ctx.get('kouwenPersonality')?.bind(agent, {
  current: (sameAgent, sameSession) => originalCurrentOwner(sameAgent, sameSession),
  signal: originalRequestSignal
})
// Dispose via the same original request cleanup.
dispose?.()
```

The registration adds one independently named scoped system section using the
official SystemPrompt registry, preserving the existing persona prefix and
suffix, runtime context, configured model/reasoning and tools. An explicitly
complete original official prompt retains precedence. No new Agent, model
request, adapter, tool, scheduling service, memory file, profile copy or network
route is created. The plugin is inert for unrelated official sessions.

Names are literal short labels, not arbitrary prompt templates. Explicitly
entered names and style are sent to the model already selected for the actual
KouWen request and may remain in that original session's history. Changing or
disabling this setting is not deletion of historical official conversations.
The settings layer does not look up old personal memory, credentials or raw
media. A current existing local memory selection remains solely the responsibility
of the original normal-memory connector.

## Verification and local package

From a checkout with only the locked official software fixture graph, run:

```sh
node --experimental-transform-types packages/dsh-personality/test/official-personality-fixture.mjs "$PWD" ABSOLUTE_OFFICIAL_FIXTURE
python3 -B packages/dsh-personality/pack_local.py NEW_EMPTY_OUTPUT_DIRECTORY
```

The independent fixture's `node_modules` and original controller source must
be previously integrity-verified. The fixture uses fictional data in a new
temporary profile, actual official alpha.1 ConfigEditor/Settings/Loader,
official AgentLoop/SystemPrompt/prompt and the existing ordinary entry.
Model chunks, client ConfigForms transport, workspace/follow, and physical
peer are controlled software substitutes. It does not install or start
Desktop, access real profiles, or invoke an external model. Alpha.2 source
interface parity is checked; installed alpha.2 full-runtime and GUI acceptance
remain pending. Do not publish or install the archive automatically.
