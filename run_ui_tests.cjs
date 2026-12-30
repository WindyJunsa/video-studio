const {spawnSync}=require('node:child_process');
for(const file of ['test_ui.cjs','test_large_ui.cjs','test_english_ui.cjs','test_chinese_ui.cjs','test_watch_ui.cjs','test_lesson_builder.cjs','test_preparation_ui.cjs','test_chatgpt_ui.cjs','test_series_ui.cjs','test_tutu_ui.cjs','test_auto_dom.cjs']){
 const result=spawnSync(process.execPath,[file],{cwd:__dirname,stdio:'inherit'});
 if(result.status!==0)process.exit(result.status||1);
}
