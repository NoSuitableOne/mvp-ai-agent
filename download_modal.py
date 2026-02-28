from modelscope import snapshot_download

local_dir = snapshot_download(
    'AI-ModelScope/bge-small-zh-v1.5',
    cache_dir='./models'
)
print("模型已下载至:", local_dir)
