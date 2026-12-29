import numpy as np

from ...geometry import OccupancyOctree


def read_octomap(path):
    import octomap

    if path.lower().endswith(".bt"):
        tree = octomap.OcTree(1.0)
        if not tree.readBinary(path):
            raise ValueError("Invalid binary OctoMap")
    else:
        tree = octomap.OcTree.read(path)
    if tree is None:
        raise ValueError("Invalid OctoMap")
    leaves = []
    odds = []
    for leaf in tree.begin_leafs():
        depth = leaf.getDepth()
        key = leaf.getIndexKey()
        leaves.append((depth, *(key[i] >> (16 - depth) for i in range(3))))
        odds.append(leaf.getValue())
    return OccupancyOctree(
        np.array(leaves, dtype=int).reshape(-1, 4), odds, tree.getResolution()
    )


def write_octomap(obj, path):
    import octomap

    if not len(obj.leaves):
        raise ValueError("Empty occupancy octree")
    tree = octomap.OcTree(obj.resolution)
    # The binding has no root constructor. Seed the path to (0,0,0)
    # and release its descendants before rebuilding the exact leaf depths.
    tree.updateNode(np.zeros(3), True, True)
    path_nodes = [tree.getRoot()]
    slots = [7] + [0] * 15
    for slot in slots:
        path_nodes.append(tree.getNodeChild(path_nodes[-1], slot))
    for i in reversed(range(len(slots))):
        tree.deleteNodeChild(path_nodes[i], slots[i])
    for row, odds in zip(obj.leaves, obj.log_odds):
        depth, *coords = map(int, row)
        node = tree.getRoot()
        for bit in reversed(range(depth)):
            slot = sum(((x >> bit) & 1) << i for i, x in enumerate(coords))
            node = (
                tree.getNodeChild(node, slot)
                if node.childExists(slot)
                else tree.createNodeChild(node, slot)
            )
        node.setLogOdds(float(odds))
    tree.updateInnerOccupancy()
    ok = tree.writeBinary(path) if path.lower().endswith(".bt") else tree.write(path)
    if not ok:
        raise OSError(f"Could not write {path}")
