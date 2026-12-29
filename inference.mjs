import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import readline from 'node:readline'

const root=process.argv[2]
const {getLlama,LlamaChatSession,QwenChatWrapper}=await import(pathToFileURL(join(root,'node_modules/node-llama-cpp/dist/index.js')).href)
const llama=await getLlama({gpu:false,build:'never',maxThreads:8})
const model=await llama.loadModel({modelPath:join(root,'model.gguf')})
const ctx=await model.createContext({contextSize:4096,threads:8})
const seq=ctx.getSequence()
for await(const line of readline.createInterface({input:process.stdin})){
 try{
 const {system,prompt}=JSON.parse(line)
 const session=new LlamaChatSession({contextSequence:seq,chatWrapper:new QwenChatWrapper({thoughts:'discourage'}),systemPrompt:system})
 const text=await session.prompt(prompt+' /no_think',{temperature:0,maxTokens:1050})
 session.dispose({disposeSequence:false})
 console.log('RESULT '+JSON.stringify({text}))
 }catch(e){console.log('RESULT '+JSON.stringify({error:String(e)}))}
}

