#ifndef XTREME_ENTRY_RING_H
#define XTREME_ENTRY_RING_H

#include <stdint.h>
#include <saturn/core.h>
#include <saturn/scene3d_faces.h>

/* Entry Hills: one resident 32x32 indexed8 ring sprite (original art) drawn
 * as a single camera-facing VDP1 quad per ring. Shares CRAM bank
 * XTREME_STAGE_TEXTURE_PALETTE_BANK with the stage textures. */
sat_result_t xtreme_entry_ring_init(void);
const sat_scene3d_material_t* xtreme_entry_ring_material(void);

#endif
