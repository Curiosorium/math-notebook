<!-- mathnb:block id=363609a4a2c71ccbe70002cddece7111 type=text -->
## 求小于 1000 的正整数中 3 或 5 的倍数之和

设 $A$ 为 3 的倍数集合，$B$ 为 5 的倍数集合。
所求为 $|A \cup B|$，注意 $|A \cap B|$ 是 15 的倍数。

<!-- mathnb:block id=48792f6ea2851fc70113e129711a608d type=ink ref=assets/ink/9517644fbaed4d211c54acc9270bbe23318a28933025eb589861da7a7f67ebb2.json -->

<!-- mathnb:block id=23af80cd1b69b7e431f6e93bd52479cf type=code -->
```python
s = sum(n for n in range(1000) if n % 3 == 0 or n % 5 == 0)
s
```
