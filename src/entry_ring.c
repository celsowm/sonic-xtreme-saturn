/* Ring sprite for the Entry Hills slice: uploaded once after the stage
 * textures (which upload the shared palette), never per frame. */
#include "entry_ring.h"
#include "stage_textures.h"
#include "entry_ring_data.h"
#include <saturn/color.h>
#include <saturn/vdp1.h>

static sat_vdp1_texture_t ring_texture;
static sat_scene3d_material_t ring_material;
static uint8_t ring_ready;

sat_result_t xtreme_entry_ring_init(void) {
    if (ring_ready) return SAT_OK;
    const sat_result_t rc = sat_tex_upload_indexed8_pixels(&ring_texture, entry_ring_pixels,
        ENTRY_RING_SIZE, ENTRY_RING_SIZE, XTREME_STAGE_TEXTURE_PALETTE_BANK);
    if (rc != SAT_OK) return rc;
    ring_material = (sat_scene3d_material_t){0};
    ring_material.kind = SAT_SCENE3D_INDEXED_TEXTURED;
    ring_material.texture = &ring_texture;
    ring_material.rgb555 = SAT_RGB555(31, 23, 4);   /* clipped-face fallback */
    ring_material.color_calc_slot = 255u;
    /* No SAT_SPRITE_FLAG_OPAQUE: index 0 stays transparent around the ring. */
    ring_material.sprite_flags = SAT_SPRITE_FLAG_HIGH_SPEED_SHRINK;
    ring_ready = 1u;
    return SAT_OK;
}

const sat_scene3d_material_t* xtreme_entry_ring_material(void) {
    return ring_ready ? &ring_material : 0;
}
