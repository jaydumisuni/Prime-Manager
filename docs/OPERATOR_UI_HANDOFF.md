# Operator UI implementation handoff — 2026-11-29

Authority: current canonical ROADMAP.md (standalone native Manager scope). The previous Prime-only roadmap revision is historical. The approved V2 renderer reference is Resources/ui-pack/Prime-Manager-UI-v2.html (SHA-256 ed4dc403a9fbe9ee2a2ca391e5bb797fa9177ad6a0ea858df325c09741283df1). Preserve it unmodified. This is a historical-data prototype, not a native application or host authority.

Owner-approved presentation: black glass and light glass, single left navigation, no Hosts page, top duplicate navigation, notification/settings icons, date, decorative product logos or bottom product badges. Accessories is a dedicated Windows Device Manager-style expandable class tree; keyboards, mice and other pointing devices, and HID remain independent classes. Live internet status must be measured rather than inferred from browser navigator.onLine. No unsupported device-control claim.

The September pre-freeze review candidate and amendments are preserved byte-for-byte in the project-local .workspace/recovery/2026-11-29 directory. Its recorded structural passes bind the older 375ca54 commit, not the current roadmap; not a source of current requirements. Do not silently promote review artifacts into governing policy.

Implementation order: prepare the functional Manager renderer and deterministic presentation checks; do not implement upstream Core subsystems. The historical reference Security page and dedicated protection/disclosure fields are excluded from active implementation. PM1 live observation/control uses the Manager-owned native Linux provider on Ubuntu; Prime integration uses the existing Prime adapter separately. PM1.5 physical proof precedes standalone production. PM2–PM5 follow the corrected roadmap. Other supported PC operating systems receive their own native providers and qualification. The owner explicitly confirmed standalone operation. Software Builder is the only packaging route.

Cookpit provides exact-head micro/heavy proof; Tenfold qualified Gen 1 supplies dependency-frontier execution. Neither can waive review, authority or physical proof. No host actions are enabled in the prototype.
