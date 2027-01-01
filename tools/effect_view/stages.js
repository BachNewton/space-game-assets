// The rooms that stand around the effects. Every scene has its floor at y = -1, its subject near (0, -1, 96.4), a wall 1.36 m to the side of it at -x,
// and is looked at along +z. A spot says how the room is laid under that: the place in the room that comes to lie at `to`, after turning the room by `turn`,
// without the parts that `hide` names.
// add: lamps for a room that has none: place in the scene and candela. box: where the camera may go, in the room's own axes. light and fill: how bright its lamps and its soft light are drawn.
const HERE = [0, -1, 96.4], WALL = [-1.36, -1, 96.6];
export default {
  hallway: { file: 'common-resolve/common_resolve_hallways.glb', near: /^(Hallway|Door|Lift)_/, lamps: 9, light: .001, fill: .10, box: [[-1.45, -1, 84], [1.45, 1.86, 105.6]], spots: { open: { at: [0, 0, 0], to: [0, 0, 0] } } },
  bridge: { file: 'common-resolve/common_resolve_bridge.glb', lamps: 9, light: .0018, fill: .2, stars: true, box: [[-6.6, 0, -5.3], [6.6, 3.5, 5.2]], spots: {
    open: { at: [-2.5, 0, .8], to: HERE }, wall: { at: [-3.6, .2, -5.35], turn: 1.35, to: WALL, hide: /^(EmergencyLockers|Benches)/ }, console: { at: [-2.4, 0, 4.0], to: [-.3, -1, 96.4], half_m: [.9, .48, .3], arc: [[.3, .0, 96.42], [-.05, -.06, 96.12]] } } },
  ward: { file: 'foregone-conclusion/foregone_conclusion_medical_bay.glb', lamps: 0, light: 0, add: [[1.1, 1.5, 94.6, 7], [-1.6, 1.5, 96, 6], [.8, 1.6, 98.6, 7]], fill: .3, box: [[-5, 0, -5], [5, 2.8, 5]], spots: { open: { at: [0, 0, 0], to: HERE } } },
};
