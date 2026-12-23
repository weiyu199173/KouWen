// The shared SDK tree terminal alone never publishes a reply. Normal private
// cleanup must settle before the worker emits a complete current suggestion.
export async function publishTeamReply(result,apiKey,clear,emit){
  await clear()
  const answer=result?.answer
  const valid=result?.projection?.source==='deepseek_team'&&result?.projection?.status==='team-complete'&&
    typeof answer==='string'&&answer.trim()&&typeof apiKey==='string'&&apiKey.trim()&&!answer.includes(apiKey.trim())
  emit(valid?{kind:'suggestion',text:answer}:{kind:'team_failure'})
}
