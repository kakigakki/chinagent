import { createApp } from 'vue'
import App from './App.vue'
// 手写体（霞鹜文楷，M4.4）：npm 包自带预分片 woff2 + unicode-range @font-face，
// 浏览器只按需拉取实际用到的分片。只引 regular——手写体只用于台词/标题，
// 加粗处由浏览器合成（faux bold），省掉 bold 全套分片。font-display: swap 包内已带。
import 'lxgw-wenkai-webfont/lxgwwenkai-regular.css'
// Design tokens 先于 style.css：daisyUI 的 kissaten 主题引用 tokens 里的变量。
import './styles/tokens.css'
import './style.css'

createApp(App).mount('#app')
