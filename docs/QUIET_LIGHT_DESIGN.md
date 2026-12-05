# Quiet light desktop refresh

The user selected and approved direction A from the interactive mockups on
2026-12-06. Quiet light uses soft neutral surfaces, a restrained blue accent,
sidebar navigation, a login list and a distinct detail panel. The alternative
was a dark slate/teal direction; it is not part of this change.

## Implementation

1. Add a shared light palette, widget styles, local painted icons and login-row
   delegate. Keep native window chrome, system fonts and keyboard focus outlines.
2. Recompose the existing locked/vault screens and dialogs. Move generator,
   backup/restore and vault settings into the sidebar. Keep Add login prominent,
   copy actions beside their fields, and clear empty/busy/error feedback.
3. Verify existing workflows plus sidebar dialogs and the generator length
   slider; inspect rendered screens and rebuild the Windows package.

Use the current PySide6 dependencies. No network assets, browser engine, new
vault capabilities or encryption/storage changes. Password inputs remain masked;
reveal labels remain non-selectable. Existing locking, clipboard cleanup,
worker invalidation and master-password confirmation remain intact. Restoring
from the unlocked backup panel first locks the vault, then uses the existing
locked-screen restore workflow. Settings show the existing fixed security
defaults and provide the existing master-password change action.

Acceptance: legible, consistent locked/list/detail/editor/generator/master and
utility dialogs; no clipped controls at the 900×680 minimum window size; all existing
tests and packaged smoke test pass. Native Linux verification remains pending.
No commit or push is authorized by this implementation request.
