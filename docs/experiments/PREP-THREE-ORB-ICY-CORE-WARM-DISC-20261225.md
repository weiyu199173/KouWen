# Optional ice-blue high-temperature core; warm outer disc stays

A separate explicit palette from e407f5447348097f98815c954d589646d5cad2e9 / 33f2a2c0c7607c99d8d09cb4690cb4d21f06860a. User asked whether the white disc light could become blue. Do not change the chosen warm default, its white-background material improvement, geometry/5% flatten/axis, transparency, 1.5x shared speed, sparse infall, native pin, controls, draw count or render budget.

`--palette ice` selects an ice-blue rather than yellow-white **high-temperature light** in the same shared accretion function; the previously colder full-disc `cold` variant is still distinct. Keep the shared warm amber and copper components, sparse warm motes, restrained local optical tint, original alpha and common material. No new separate blue ring or bright emissive sphere; the same warm/ice light is also sampled by the existing front and bent disc. Default `--palette warm` remains unchanged; ordinary WebP default remains unchanged; no CSS resize, native or permission change.

Actual locked Three r180 Node 8/8, real source/geometry and shared palette uniform, exact same disc/lens positions, explicit setup, default. Python preview route/test 6/6 with exact archive (no skip): verified explicit 'ice' only for Three, no new commands. Mesa GLES3.2 four scene draws at logical 176×139, warm and ice on synthetic deep navy and pure white: original e407 warm RGBA and new default warm RGBA match exactly at phase 1.2 s; original/new warm raw alpha equal, ice/warm raw alpha masks equal (same parameters and same phase). Black center remains [0,0,0,255]. Cold-blue light is visually distinct without changing opacity. Actual user display/color preference and fan load remain unverified for this alternate. No desktop sampling, external model or user device.

```
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m desktop.qa.native_three_orb_preview \\
 --renderer three --three-archive /absolute/three-0.180.0.tgz \\
 --palette ice --optical-edge --confirmed-read-only-orb-preview --glass-sample
```
Switch only `ice` to `warm` for the existing exact default. Read-only preview; no new cue implies task execution, speech or permission. State animation work remains a separate independent branch.
