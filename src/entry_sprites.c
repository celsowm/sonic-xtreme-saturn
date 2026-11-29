/* Ring and palm sprites for the Entry Hills slice: uploaded once after the
 * stage textures (which upload the shared palette), never per frame. */
#include "entry_sprites.h"
#include "stage_textures.h"
#include "entry_ring_data.h"
#include <saturn/color.h>
#include <saturn/vdp1.h>

static sat_vdp1_texture_t ring_texture, palm_texture;
static sat_scene3d_material_t ring_material, palm_material;
static uint8_t sprites_ready;

static void sprite_material(sat_scene3d_material_t* m, const sat_vdp1_texture_t* tex,
                            uint16_t fallback) {
    *m = (sat_scene3d_material_t){0};
    m->kind = SAT_SCENE3D_INDEXED_TEXTURED;
    m->texture = tex;
    m->rgb555 = fallback;               /* clipped-face fallback */
    m->color_calc_slot = 255u;
    /* No SAT_SPRITE_FLAG_OPAQUE: index 0 stays transparent around the art. */
    m->sprite_flags = SAT_SPRITE_FLAG_HIGH_SPEED_SHRINK;
}

sat_result_t xtreme_entry_sprites_init(void) {
    if (sprites_ready) return SAT_OK;
    sat_result_t rc = sat_tex_upload_indexed8_pixels(&ring_texture, entry_ring_pixels,
        ENTRY_RING_SIZE, ENTRY_RING_SIZE, XTREME_STAGE_TEXTURE_PALETTE_BANK);
    if (rc != SAT_OK) return rc;
    rc = sat_tex_upload_indexed8_pixels(&palm_texture, entry_palm_pixels,
        ENTRY_PALM_SIZE, ENTRY_PALM_SIZE, XTREME_STAGE_TEXTURE_PALETTE_BANK);
    if (rc != SAT_OK) return rc;
    sprite_material(&ring_material, &ring_texture, SAT_RGB555(31, 23, 4));
    sprite_material(&palm_material, &palm_texture, SAT_RGB555(5, 15, 5));
    sprites_ready = 1u;
    return SAT_OK;
}

const sat_scene3d_material_t* xtreme_entry_ring_material(void) {
    return sprites_ready ? &ring_material : 0;
}

const sat_scene3d_material_t* xtreme_entry_palm_material(void) {
    return sprites_ready ? &palm_material : 0;
}
