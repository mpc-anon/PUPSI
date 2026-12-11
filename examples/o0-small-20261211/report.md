# O0小档真实对照

small only, N=32/party, 50% overlap, delta=100,m=1,nmax=32,legacy1024,4workers,unshaped local Docker loopback

最终双方各32元素、内容不同，交集16元素；相同哈希及容量，三次新密钥。云端和逐次插入交替运行，再运行批量插入。未运行大档。

| 路径 | 含准备总时间(s) | 准备后累计更新(s) | 总通信(MB) |
|---|---:|---:|---:|
| 云端一次求交 | 3.405945 | 0.000000 | 0.239497 |
| 空集32轮，每轮每方1元素 | 3.517438 | 2.394593 | 9.643606 |
| 空集1轮，每方批量32元素 | 2.269077 | 1.303070 | 7.098494 |

云端上传完成后，R等待响应并恢复O0平均2.316774s，其中R解密、求值和恢复集合平均0.025103s；CS记录的加密卷积与掩码墙钟共2.276787s。未计CPU时间，不能把墙钟当CPU消耗。

空集模式使用已知I0为空的有效预置状态测试，真实建立并交换所有空桶密文，真实执行OT/私有匹配及所有更新。原实现称preset_initial_state；不是非空集合的免费求交，也不是云端初始化复现。每个阶段核对独立明文oracle，所有最终元素完全一致。

总时间为协议各阶段两方最大墙钟之和，不含Python进程启动、磁盘输出及oracle核验；阶段间存在微小边界差异。满集合初始化含密钥、base OT、缓存、上传、云计算等待和恢复。空集初始化含密钥、base OT、有效空桶缓存；后续更新计入多项式、加密、匹配及通信。不计云账单或云CPU，不等于能够删除在线等待时间。

delta100此处Nmax32<=delta，桶不可能溢出；这不认证大档delta100原桶数公式。1024位为显式legacy性能配置，不代表128位计算安全。局部Python参考后端、一个桶、未限速loopback、3次样本，不能外推大档、最优原生实现或Liu2026对比。当前云桶间执行仍顺序，本实验没有证明云端已达到最快。

## 复现（PowerShell）

解压source.zip，在源码目录执行；每次使用新的results目录：

```powershell
docker build -t pupsi:o0 .
docker run --rm -e PYTHONPATH=/src --mount "type=bind,source=$($PWD.Path),target=/src" -w /src --entrypoint python pupsi:o0 scripts/compare_o0.py --output results/o0-NEW
```

基础镜像镜像站不可用时，可加build参数PYTHON_IMAGE=registry-1.docker.io/library/python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c。
