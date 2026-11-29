/* Entry Hills VDP2 backdrop: one upload at start-up, a scroll per frame. */
#include "entry_backdrop.h"
#include "entry_backdrop_data.h"
#include <saturn/palette.h>
#include <saturn/vdp2.h>
#include <saturn/vdp2_color_calc.h>
#include <saturn/vdp2_compose.h>

static uint16_t map_scratch[SAT_VDP2_NBG0_MAP_CELLS];
static sat_palette_t backdrop_palette;

sat_result_t xtreme_entry_backdrop_init(void) {
    /* Claim a CRAM bank through the registry so the panorama never shares
     * one with Sonic; refuse the banks the HUD (0) and stage (7) write. */
    sat_result_t rc = sat_palette_register(entry_backdrop_palette, &backdrop_palette);
    if (rc != SAT_OK) return rc;
    uint16_t bank = 0;
    rc = sat_palette_bank(backdrop_palette, &bank);
    if (rc != SAT_OK) return rc;
    if (bank == 0u || bank >= 7u) return SAT_ERR_CAPACITY;
    const sat_vdp2_nbg0_config_t config = {
        SAT_VDP2_CHAR_SIZE_1X1, SAT_VDP2_COLOR_MODE_256, 0x3Bu, 1u, 0u
    };
    rc = sat_vdp2_nbg0_init(&config);
    if (rc != SAT_OK) return rc;
    rc = sat_vdp2_nbg0_upload_indexed8(entry_backdrop_pixels, ENTRY_BACKDROP_W,
                                       ENTRY_BACKDROP_H, bank, map_scratch);
    if (rc != SAT_OK) return rc;
    /* NBG0 shows only inside window 0, which follow() fits to the band's
     * on-screen rows each frame; window 1 is defined empty (start > end). */
    const sat_vdp2_window_rect_t band = {0u, 0u, 319u, ENTRY_BACKDROP_H - 1u};
    const sat_vdp2_window_rect_t none = {1u, 1u, 0u, 0u};
    rc = sat_vdp2_window_set_rect(0u, &band);
    if (rc == SAT_OK) rc = sat_vdp2_window_set_rect(1u, &none);
    if (rc != SAT_OK) return rc;
    sat_vdp2_screen_window_t win;
    sat_vdp2_screen_window_default(SAT_VDP2_SCREEN_NBG0, &win);
    win.w0 = SAT_VDP2_WINDOW_AREA_INSIDE;
    rc = sat_vdp2_screen_window_set(&win);
    if (rc != SAT_OK) return rc;
    rc = sat_vdp2_nbg0_set_priority(XTREME_ENTRY_BACKDROP_PRIORITY);
    if (rc != SAT_OK) return rc;
    rc = sat_vdp2_sprite_set_priority(XTREME_ENTRY_SPRITE_PRIORITY);
    if (rc != SAT_OK) return rc;
    return sat_vdp2_sprite_color_calc_configure_alpha(XTREME_ENTRY_SPRITE_PRIORITY);
}

sat_result_t xtreme_entry_backdrop_follow(const sat_camera3d_t* camera, uint16_t screen_h) {
    /* Horizon row = h/2 - f*tan(pitch) with f = (h/2)/tan(30 deg) for the
     * 60-degree chase FOV; tan(pitch) from the eye->target slope. */
    const int64_t dy = (int64_t)camera->eye.y - camera->target.y;
    int64_t dz = (int64_t)camera->eye.z - camera->target.z;
    if (dz < 0) dz = -dz;
    int32_t horizon = (int32_t)screen_h / 2;
    if (dz > 0) {
        const int64_t f_q8 = (int64_t)screen_h * 222;   /* (h/2)/tan30 = h*0.866 -> *256 */
        int64_t shift = (f_q8 * dy / dz) >> 8;
        if (shift > 4096) shift = 4096;
        if (shift < -4096) shift = -4096;
        horizon -= (int32_t)shift;
    } else {
        horizon = -4096;    /* looking straight down: band far above */
    }
    /* Screen row r shows band row r + y: the band covers rows -y .. H-1-y. */
    const int32_t y = (int32_t)ENTRY_BACKDROP_HORIZON_ROW - horizon;
    int32_t top = -y, bottom = (int32_t)ENTRY_BACKDROP_H - 1 - y;
    if (top < 0) top = 0;
    if (bottom > (int32_t)screen_h - 1) bottom = (int32_t)screen_h - 1;
    /* Band entirely off screen (steep debug overview): empty window. */
    const sat_vdp2_window_rect_t band = top > bottom
        ? (sat_vdp2_window_rect_t){1u, 1u, 0u, 0u}
        : (sat_vdp2_window_rect_t){0u, (uint16_t)top, 319u, (uint16_t)bottom};
    sat_result_t rc = sat_vdp2_window_set_rect(0u, &band);
    if (rc != SAT_OK) return rc;
    /* Very slow parallax: far scenery drifts 1 px per 4 m of lateral motion. */
    const uint16_t x = (uint16_t)(((camera->eye.x >> 16) / 4) & (ENTRY_BACKDROP_W - 1u));
    const sat_vdp2_scroll_t scroll = {x, 0u, (uint16_t)((uint32_t)y & 511u), 0u};
    return sat_vdp2_nbg0_set_scroll(&scroll);
}

uint16_t xtreme_entry_backdrop_void_rgb555(void) {
    return ENTRY_BACKDROP_VOID_RGB555;
}
