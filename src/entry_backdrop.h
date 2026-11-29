#ifndef XTREME_ENTRY_BACKDROP_H
#define XTREME_ENTRY_BACKDROP_H

#include <saturn/core.h>
#include <saturn/scene3d.h>

/* Entry Hills VDP2 composition (all through installed LibSaturn):
 *   NBG0  priority 3: original 512x256 indexed8 panorama (mountains, far
 *         jungle, cloud sea), index 0 transparent over the line-colour sky;
 *   VDP1  priority 6: the 3D world; distance-faded faces use the alpha
 *         colour-calc slots (selector priority 5) and blend into NBG0. */
#define XTREME_ENTRY_SPRITE_PRIORITY 6u
#define XTREME_ENTRY_BACKDROP_PRIORITY 3u

sat_result_t xtreme_entry_backdrop_init(void);
/* Back-screen colour below the band (the painting's deep blue void). */
uint16_t xtreme_entry_backdrop_void_rgb555(void);
/* Scroll the panorama so its horizon row tracks the camera horizon. */
sat_result_t xtreme_entry_backdrop_follow(const sat_camera3d_t* camera, uint16_t screen_h);

#endif
