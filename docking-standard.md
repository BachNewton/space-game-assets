# Docking standard

**Every starship can connect to every other starship, and every starship can dock at every space station.** Friend or enemy, any
culture, any size. Engineers build docking once and it works for every pair. Where another guide in this project differs on docking, this
file wins.

- **Three sizes of port.** A smaller port always connects to a larger one. The passage is then as wide as the smaller of the two.

  | Size | Collar across | Opening | For | Marker |
  |---|---|---|---|---|
  | Small | 2.4 m | 1.6 m | people | `Collar_nn` |
  | Medium | 5 m | 4 m | cargo, and groups side by side | `CollarMedium_nn` |
  | Large | 10 m | 8 m | vehicles and bulk cargo | `CollarLarge_nn` |

- **How sizes fit together.** The closed door of a medium port has a small collar in its middle. The door of a large port has a medium
  one, with a small one in the middle of that. Two ports of one size open fully.
- **Everyone has a small port.** Every starship has at least one, and every station has one at each starship berth, so size never stops
  two of them from connecting. Medium and large ports are extras, where a ship's size and work call for them.
- **One look where they meet.** Every collar is round, with 12 bolts. The hull around it can look like anything.
- **Ports reach out.** A ship's collar sits on a short tunnel that extends out of the hull, so ships with awkward shapes can still meet.
  It reaches at least 6 m. Its clip is the marker's name with `_Extend`, such as `Collar_01_Extend`, played backward to pull it in.
- **One marker.** It sits in the middle of the collar's outer face, with -Y pointing straight out and +Z up. When the port
  extends, the marker moves with it. Two ships are docked when two markers meet face to face, turned to whatever angle keeps the hulls apart.
- **`Port_nn` stays as it is.** Every small port also has the older marker `Port_nn`, with the same number, for wiring that already uses it.
  Which way that one points differs between ships, so new wiring uses `Collar_nn`.
- **Stations take strangers.** A berth is built for its own culture's ship, but its gangway reaches the collar of any ship. A ship
  too large for the berth stays outside it and connects by an outer collar.
- **Nothing touches but the collars.** No other part of either hull, or of the station, is in the way.
