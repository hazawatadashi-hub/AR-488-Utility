# AR488 Utility macOS 完成版 .app 作成キット

このフォルダを GitHub にアップロードして、GitHub Actions を1回実行すると、
Python不要で起動できる `AR488 Utility.app` が生成されます。

## 使い方

1. GitHubで新しいリポジトリを作成
2. このフォルダの中身をアップロード
3. GitHubの `Actions` タブを開く
4. `Build macOS AR488 Utility.app` を選択
5. `Run workflow` を押す
6. 完了後、`AR488 Utility-macOS` というArtifactをダウンロード
7. ZIPを展開すると `AR488 Utility.app` が入っています

## 注意

このChatGPT環境はLinuxのため、macOS用バイナリを直接ビルドできません。
macOSの `.app` はmacOS上、またはGitHub ActionsのmacOSランナー上で作成する必要があります。
