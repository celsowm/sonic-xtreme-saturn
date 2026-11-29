#ifndef XTREME_ENTRY_SPRITES_H
#define XTREME_ENTRY_SPRITES_H

#include <stdint.h>
#include <saturn/core.h>
#include <saturn/scene3d_faces.h>

/* Entry Hills 2D scenery: resident indexed8 sprites (original art) drawn as
 * one camera-facing VDP1 quad each -- a 32x32 ring and a 64x64 palm. They
 * share CRAM bank XTREME_STAGE_TEXTURE_PALETTE_BANK with the stage. */
sat_result_t xtreme_entry_sprites_init(void);
const sat_scene3d_material_t* xtreme_entry_ring_material(void);
const sat_scene3d_material_t* xtreme_entry_palm_material(void);

#endif
