import { createApp } from 'vue'
import App from './App.vue'
// 手写体（霞鹜文楷，M4.4）：npm 包自带预分片 woff2 + unicode-range @font-face，
// 浏览器只按需拉取实际用到的分片。只引 regular——手写体只用于台词/标题，
// 加粗处由浏览器合成（faux bold），省掉 bold 全套分片。font-display: swap 包内已带。
import 'lxgw-wenkai-webfont/lxgwwenkai-regular.css'
// Design tokens 先行（颜色/圆角/阴影的唯一来源），motion.css 是动效时长/缓动 tokens
// + 全部 Transition 类（Q13），style.css 只剩 Tailwind + 少量全局工具类。
import './styles/tokens.css'
import './styles/motion.css'
import './style.css'

createApp(App).mount('#app')
