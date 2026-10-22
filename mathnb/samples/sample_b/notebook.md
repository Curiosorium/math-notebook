<!-- mathnb:block id=722aff685e854b171c35315980ad4d16 type=text -->
## 带方向的填充三角形

以 $[v_0,v_1,v_2]$ 为例，边界算子给出

$$\partial[v_0,v_1,v_2] = [v_1,v_2] - [v_0,v_2] + [v_0,v_1].$$

<!-- mathnb:block id=af622cecf789e243aba1261813d86f45 type=diagram ref=assets/diagrams/9a9ca3f23367b09f5dda439c250c5e3e060b8d41b1f6149ca7b0c0d789e0e1d9.json -->

<!-- mathnb:block id=ceb27d0ecbad155d3fd09806858009d1 type=ink ref=assets/ink/ce9a3ee0ca2d6b1bf04fd0c3f483a4d9a4f220cd94c0ced9e2be3c42aacdd863.json -->

<!-- mathnb:block id=0848555572f7c1efe7cce42b576aa7b0 type=code -->
```python
from sympy import Matrix

D1 = Matrix([[-1, -1, 0], [1, 0, -1], [0, 1, 1]])
D2 = Matrix([[1], [-1], [1]])
D1 * D2  # 3×1 零矩阵
```

<!-- mathnb:block id=a739c54252fb8defc267d959271674ea type=reference title="教材第 1 页" ref=assets/books/338983556b799d79cfdcf9380d22f3822c0589f77f78f77416500fdf25721056.pdf -->
