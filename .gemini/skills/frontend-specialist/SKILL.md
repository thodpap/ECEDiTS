---
name: frontend-specialist
description: Expert in the ECEDiTS demo frontend (React, SVG maps, live auctions). Use when updating the NetworkMap, AuctionView, or handling real-time cluster visualizations.
---

# ECEDiTS Frontend Specialist

This skill provides expertise for the ECEDiTS `demo_frontend` project.

## Network Map Implementation Details

The `NetworkMap.tsx` component is an interactive SVG map representing the ECEDiTS global topology.

### State and Interaction
- **Node Positions**: Stored in `nodePositions` state. Nodes default to calculated initial positions (Global Marketplace at `(500, 80)`), but are independently draggable.
- **ViewBox**: Panning and zooming is managed via the SVG `viewBox` state (`{x, y, w, h}`).
- **Coordinate Math**: When dragging a node or panning the map, the component calculates the accurate SVG scale using `SVGElement.getBoundingClientRect()` mapped against `e.movementX/Y` and the current `viewBox` dimensions.

### Data & Visualization
- **`/api/clusters`**: Fetches registered active clusters to build the cluster nodes.
- **`/api/clusters/:id/workers`**: Fetches underlying CPU/GPU workers for a specific cluster.
- **`/api/auctions`**: Drives live visual representation. When an auction's status is `active`, animated dashed golden rays are drawn from the Global Marketplace to the active clusters to visualize the live bidding process.

### Rules for Further Modification
1. **SVG Layering**: Always place connecting paths and lines *before* (above) the `<g>` node groupings in the SVG DOM so that nodes render on top of lines.
2. **Styling Variables**: Use the existing global CSS variables defined in the system (e.g., `var(--accent-blue)`, `var(--accent-orange)`, `var(--accent-green)`, `var(--text-secondary)`).
3. **Event Listeners**: Ensure mouse event handlers (`onMouseUp`, `onMouseLeave`) are placed on the wrapping container rather than individual nodes to prevent drag interruptions.
