# Update 4 match rules

This is an experimental host editor for generated New Earth games. The multiplayer-enabled builds compiled. No multiplayer testing has been performed.

## Setting up a match

Enable World Settings and Local-host multiplayer on every PC. From the in-game host menu, choose a generated map and open **Advanced mode → Players → Match rules**. Everyone needs the same build and feature set. The host chooses the rules.

- **Gold** accepts 1–100,000 per seat. Zero uses the world amount.
- **Fleet** inherits the complete world loadout by default. A seat can instead use Single, War or Merchant with that preset's supplies. With Navy, the lead captain level comes from the world setup. Custom escort ranks and individual cargo apply to seats using the world loadout.
- **Start** assigns one of the layout's available starting positions to a seat. Assign each numbered position at most once. Auto fills remaining positions. It cannot place a ship on a new, unverified piece of coast.
- **Group** assigns A–D or None. Group placement minimises the total squared distance between grouped starts while respecting fixed choices. This does not change diplomacy. Under **Explore → Charts and sight**, shared charts and live sight use these groups. In shared-flag co-op, use the common chart and leave group rules off.
- **Pirate clearance** rejects maps where a starting position is closer to a pirate island's footprint than the selected radius. It does not make ships immune to attacks during play.

Seats correspond to scenario starts, not connection order. The first four use native owners 0, 7, 8 and 9. Larger rooms add 1, 2, 3 and 4. Leave rows 5–8 at their defaults for rooms of up to four people. The larger scenario still needs standard visibility, no AI and no custom island or climate starts. Seat assignments can rearrange existing positions.

## Reviewing the map

Choose **Map approval → Everyone must accept** to require unanimous approval. The host and each guest see a read-only summary after the map is rebuilt on their PC. The diagram shows approximate island positions and sizes. An Unexplored chart remains covered. Check **I am ready** and select **Accept map** within 20 seconds. Declining or timing out stops agreement on that map. The host can return to the editor and offer another one.

Each PC validates its settings, content and generated scene before continuing. Approval is for the offered map only. This is a unanimous vote on one map at a time.

## Compatibility

The additional pirate fleet behaviours and Venetian price changes rely on single-player controllers. The network editor keeps those controls disabled. Existing network faction frequency rules still apply. The settlement preferences, seat setup, shared chart rules and disaster options travel with the agreed map. Rejoining a native network save does not restore single-player chart names or a single-player disaster checkpoint. Map approval, grouping, multiplayer sight and simulation synchronisation still require live checks.
