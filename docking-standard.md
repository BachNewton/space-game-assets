# Docking standard

**Every starship can connect to every other starship, and every starship can dock at every space station.** Friend or enemy, any
culture, any size. Engineers build docking once and it works for every pair. Where another guide in this project differs on docking, this
file wins.

- **Three sizes of port.** A smaller port always connects to a larger one. The passage is then as wide as the smaller of the two.

  | Size | Collar across | Opening | For | Marker |
  |---|---|---|---|---|
  | Small | 2.4 m | 1.6 m | people | `Port_nn` |
  | Medium | 5 m | 4 m | cargo, and groups side by side | `PortMedium_nn` |
  | Large | 10 m | 8 m | vehicles and bulk cargo | `PortLarge_nn` |

- **How people pass.** Through a small port they go crouching, with the `Crouch` movement: the way from the lobby to the far side of the collar
  has room for a person 1.3 m tall and 0.6 m wide, and nothing to catch on. Through a medium or large port whose whole door opens
  they walk upright. Not every one does: on the Common Resolve a medium collar is only a stronger hold for larger partners. Its door stays
  shut, and people still pass crouching through the small hatch in its middle. Inside each ship, where the way ends, there is room to stand.
- **How sizes fit together.** The closed door of a medium port has a small collar in its middle. The door of a large port has a medium
  one, with a small one in the middle of that. Two ports of one size open fully.
- **Everyone has a small port.** Every starship has at least one, and every station has one at each starship berth, so size never stops
  two of them from connecting. Medium and large ports are extras, where a ship's size and work call for them.
- **One look where they meet.** Every collar is round, with 12 bolts. The hull around it can look like anything.
- **Ports reach out.** A ship's collar sits on a short tunnel that extends out of the hull, so ships with awkward shapes can still meet.
  It reaches at least 6 m. Its clip is the marker's name with `_Extend`, such as `Port_01_Extend`, played backward to pull it in.
- **The docking space.** One round shape around the line through a port settles for every pair at once whether two hulls fit together. Its radius, by the distance behind the
  faces that meet:

  | Behind the faces | 0 m | 5 m | 10 m | 20 m | 40 m | 80 m and more |
  |---|---|---|---|---|---|---|
  | Radius | 20 m | 75 m | 90 m | 90 m | 90 m | 90 m |

  A **station** leaves that space free in front of a collar in each starship berth, also while its own ships lie in all the others. So its collars stand farther out than anything
  else within 90 m. A **ship** has at least one small port behind which it fits into that space, with the collar reached out 6 m. So no other part of it stands in front of that
  collar. Whatever passes alone then docks with everything else that passes, comes in straight and leaves straight. `python tools/docking.py` checks every ship and station.
  Older models that don't pass are named there, with the reason; they wait to be built anew.
- **One marker.** It sits in the middle of the collar's outer face, with -Y pointing straight out and +Z up. On a port that faces up or down,
  +Z points to the bow. When the port
  extends, the marker moves with it. Two ships are docked when two markers meet face to face, turned to whatever angle keeps the hulls apart.
- **Only collars are called ports.** Numbers start at 01. On a station, the marker sits on the end of the gangway and moves with it. The
  point where landing gear meets the ground is `Gear_Contact`, and a point that clamps hold is `Clamp_Point_nn`. `tools/ports.py` checks
  that every port marker sits at a collar and points out of it.
- **Stations take strangers.** A berth is built for its own culture's ship, but its gangway reaches the collar of any ship. A ship
  too large for the berth stays outside it and connects by an outer collar.
- **Shuttlecraft land inside.** Every station has a cargo bay that any shuttlecraft can fly into: `interior-standard.md`, "Space stations".
- **Nothing touches but the collars.** No other part of either hull, or of the station, is in the way.
