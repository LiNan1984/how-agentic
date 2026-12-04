# 四段短片新增图像提示词

生成方式：Codex 内置图像工具。两图均使用 `reveal-before-v1.png` 作为角色、材质与厨房光线参考；不是视频截帧。图像用于对应视频服务请求的参考图，不能保证服务严格保持首帧。

## s01-keyframe-v1.png

Create ONE cinematic 16:9 film still, shot s01 of Gudang's Kitchen. The attached reference is the STRICT character, material, kitchen and warm lighting reference. Same original squat dusty blue felt bird, enormous ivory three-lobed toque, small orange beak and feet, brick-red felt apron with ONE cream square pocket. Same dark teal wall, wood counter and softly blurred shelf with two glass jars, light from left. This is an earlier medium shot: the chef stands on the wooden countertop at screen left with both short wings resting naturally on its hips, intensely serious, looking down at an EMPTY section of countertop to its right as if preparing an extremely important dinner. Full hat and feet visible. Reframe enough that NO plate, cloche, noodles, cup or food is visible anywhere; they are outside this shot. Preserve recognizable handmade felt appearance and beautiful film lighting, shallow depth of field. Composition leaves quiet empty counter on right, humorous solemn attitude. Single image, no collage, no captions, no writing, no logos, no extra limbs.

## s02-keyframe-v1.png

Generate ONE 16:9 cinematic close-up film still for shot s02 of Gudang's Kitchen. Use attached image strictly as material, character colors and kitchen lighting reference. Camera now faces a small prep area on the SAME honey-brown wooden countertop, dark teal wall and warm light from left. A small brushed-metal kettle with a black loop handle stands solidly on the right, thin wisps of steam from the spout; a simple metal teaspoon lies flat on the counter in front-left of it. At the far LEFT edge, show a cropped portion of the same dusty turquoise felt bird's body and brick-red apron, with its naturally short round felt wing reaching only a tiny distance to touch the spoon handle. Wing visibly attached to body at the crop boundary, no detached hand, no human fingers. The kettle feels like a tabletop prop at the bird's scale. This is a mysterious cooking insert: NO noodles, NO cup, NO food, NO plate, NO cloche. No chef's face or giant hat in this tight composition. Felt stop-motion craft aesthetic, tactile materials, subtle steam, beautiful shallow-focus warm lighting. Static initial frame with clear practical geometry and room for steam to swell. No words, labels, branding, captions or collage.

## 视频提示词

第一段使用 `s01-video-prompt-v1.txt`，第二段使用 `s02-video-prompt-v1.txt`，第三段初次使用 `s03-video-prompt-v1.txt`；服务端报告生成音轨检查失败后，以明确安静环境、无对白配乐的 `s03-video-prompt-v2.txt` 再尝试一次。第四段复用 `reveal-pilot-v1.mp4`，其提示词为 `reveal-pilot-prompt-v2.txt`。
