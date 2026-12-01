# 锐谱 · 共享园艺工具电池冷却验台

薄荷社区的工具馆有一位库管与三名验台志愿者。过去靠 `薄荷机具归还试台.csv` 同时记未加载冷却、充放凭证和工具接口。不同代工具插口容易混领，刚归还热件的最新实读经常没有随同台账。锐谱关联合成机具和台架试段，以实际记录审核借出。

## 启动

```bash
cp .env.example .env
docker compose up -d --build --wait
docker compose exec -T backend python -m scripts.seed_demo
curl -fsS http://localhost:18667/health
```

网关、API 与数据库端口 18667/19667/18167。FastAPI、Python worker、PostgreSQL、Redis 和 Nginx 五服务，`/openapi.json` 可见接口。安装依赖后可在 backend 配置 `PROJECT_ID`、`DATABASE_URL`、`REDIS_URL`、`JWT_SECRET`，启动 `uvicorn main:app` 和 `python -m core.queue_worker`。源码在 domain，约束在 migrations。seed 有两个接口工具、一个电池和 126 条模拟温降参考。MIT License。

库管 `admin / admin-wangxu-demo` 维护接口实物和独立签借；验台员 `operator / operator-wangxu-demo` 写充放凭证、无载温度；观察员 `viewer / viewer-wangxu-demo` 读履历。通过 `/auth/login` 获取 JWT Bearer。

## 试台流程

1. 09:00 核对电池 `PACK-MINT` 和工具 `TOOL-MINT` 的 `PORT-NEW`。
2. 09:05 登互异的充电与放电回执，标出末次卸载时间。
3. 09:15 记录相对卸下时间的实际测点，仍处于台架最短冷却期时不借出。
4. 09:35 对无载试段调用样条回归获取预测同类温降范围。
5. 09:45 有测点超出本台架阈的较早曲线保留证据，不能签贷。
6. 10:00 重录实际分段后收最新末点。冷却中途接回工具试转时，验台员可补记接回、再卸下的实际时刻；末段自末次卸下后的首个无载测点起算，原模型重算温降，单独满足原休止时长与签借条件才放行。拒绝用旧型机具装接。
7. 10:15 独立库管核台架、接口、温度、充放回执，并签与当期记录同码的借出单。晚到的带载记录切断待签试段，旧判分即使后来算完也作废；补记与签单同时提交则补记先成就按新试段核验。查借出单接口时，已签单仍给出当时的分段起点、测点和判分。

拟合把温升按起始差归一，时间用二次样条映射，与环境和初始差一起标准化后以 Elastic Net 回归。区间用参考拟合残差绝对值 P90 构造，保留源摘要。阶段由装载凭证和当前休止测点构成，签单再核对实际温度轨迹、配置阈和接口，不允许早期历史替换最新实测。补记接口为 `POST /packs/{code}/loads`，签单可在 `trial` 字段内原子补记带载。
