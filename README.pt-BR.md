# Lightman Studio · Revisão de entrevistas

[English](README.md) · [Resultados e método](docs/evaluation.md) · [Privacidade](SECURITY.md)

## Comece pelo exemplo

Extraia o ZIP e abra [index.html](index.html) no navegador. Escolha **Inclinação**, aos 7,96 s. Use **Rever a 0,5×** e **Ouvir contexto**. Na página inicial, alterne entre **Mesma entrega**, **Outra pessoa** e **Outro destino**. O horário continua diferente. A interpretação depende de quem respondeu e de qual episódio está em discussão.

O vídeo é uma entrevista pública. O exemplo dos horários é fictício. A versão em arquivo usa resultados pré-calculados. Para executar a comparação pelo servidor local, use `python start.py`.

## Use a webcam

1. No Windows de 64 bits com Python 3.11, consulte os [termos dos modelos](THIRD_PARTY.md). Rode **Setup.cmd** uma vez com acesso à internet. Depois abra **Run Lightman.cmd**.
2. Escolha **Testar sem câmera** para reproduzir a entrevista no ritmo da captura. Use **Iniciar captura** apenas com autorização. A primeira inicialização pode levar alguns segundos.
3. Mantenha um rosto em foco e fale naturalmente. A referência visual usa 40 amostras de um único rosto. A referência de voz usa as primeiras 50 estimativas válidas do microfone. Se a pessoa mudar, use **Recalibrar rosto e voz**. O sistema não autentica identidades.
4. Marque 1 ou 2 para as respostas e 3 para perguntas. Confirme quem falou. Confira pelo lápis os trechos em amarelo antes de comparar. A transcrição aparece depois de uma pausa ou de até nove segundos de áudio, mais o tempo de processamento.
5. Use **Parar e revisar até 45 s** ou **Parar e descartar**. Ao revisar, volte ao áudio original, compare A/B e exporte apenas o necessário. Fechar a aba descarta alterações não exportadas. Encerre o servidor com Ctrl+C.

## O que melhorou

O Whisper Small com a nova segmentação caiu de 2.156 para 818 edições em 2.691 palavras de referência. A taxa de erro passou de 80,12% para 30,40% nas 30 amostras de desenvolvimento. Em seis trechos posteriores das mesmas entrevistas, foi 29,37%. Em 12 frases lidas do FLEURS, foi 8,60%. Sem fila limitada e sem câmera nos três ensaios de transcrição.

As regras eliminaram sete alertas em 28 exemplos fictícios sem divergência comparável e conservaram as 12 diferenças esperadas. Essa amostra serviu ao desenvolvimento. Não mede falsos positivos em pessoas reais. Nenhum resultado permite concluir mentira, intenção, culpa, emoção interna ou diagnóstico.

O vídeo e os sinais ficam na máquina. As exportações podem conter texto sensível, medições e notas. Proteja esses arquivos. Se o Windows bloquear o acesso, confira as permissões para aplicativos de área de trabalho e se outro programa está usando a câmera. Se faltar algum modelo, execute o instalador novamente. Um arquivo alterado exige conferência antes de ser substituído.
