# API Reference

Use `import geomio as g` to access every member below. Start with the [geometry model](/guide/) for array ownership and validation rules, or check the [file format table](/guide/formats) before exporting.

```python
import geomio as g

grid = g.VoxelGrid([[0, 0, 0], [1, 0, 0]], voxel_size=0.5)
surface = g.convert(grid, g.TriangleMesh)
print(surface.faces.shape)
```

Select a class to see its constructor, attributes, methods, direct conversions and export formats. Array parameters also accept numeric sequences where their shape and dtype are compatible.

<!--@include: ./.vitepress/api-index.md-->
