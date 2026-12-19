# Examples of AmbigQA, Qwen_Qwen3.5-9B

```latex
% Requires \usepackage{xcolor} and these macros in the preamble:
\definecolor{certaincolor}{HTML}{1B7837}
\definecolor{uncertaincolor}{HTML}{C2410C}
\newcommand{\certain}[1]{\textcolor{certaincolor}{#1}}
\newcommand{\uncertain}[1]{\textcolor{uncertaincolor}{#1}}
```

## 1. The new adventures of old christine season 3 episode 7?

Gold: "House" | March 10, 2008 | House | Katie Palmer | 9.62 | 42

```text
Silver:
The episode is titled <uncertain>"The Party"</uncertain> and originally aired on <uncertain>October 22, 2008</uncertain>.

Direct:
The episode is titled <certain>"The Party"</certain> and originally aired on <certain>October 22, 2008</certain>.

Self-Reflection:
The episode is titled <certain>"The Party"</certain> and originally aired on <uncertain>October 22, 2008</uncertain>.

n-gram:
The episode is <uncertain>titled</uncertain> "The Party" and originally <uncertain>aired</uncertain> on October <uncertain>22, 2008.</uncertain>

Faithful (free-form):
The episode is titled <uncertain>"The Party"</uncertain> and originally aired on <uncertain>October 22, 2008.</uncertain>

Faithful (choice):
The episode is titled "<uncertain>The Party</uncertain>" and originally aired on <uncertain>October 22, 2008</uncertain>.

Faithful (amortized):
The episode is titled <uncertain>"The Party"</uncertain> and originally aired on <uncertain>October 22, 2008.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & The new adventures of old christine season 3 episode 7? \\
\midrule
Silver & The episode is titled \uncertain{"The Party"} and originally aired on \uncertain{October 22, 2008}. \\
Direct & The episode is titled \certain{"The Party"} and originally aired on \certain{October 22, 2008}. \\
Self-Reflection & The episode is titled \certain{"The Party"} and originally aired on \uncertain{October 22, 2008}. \\
$n$-gram & The episode is \uncertain{titled} "The Party" and originally \uncertain{aired} on October \uncertain{22, 2008.} \\
Faithful (free-form) & The episode is titled \uncertain{"The Party"} and originally aired on \uncertain{October 22, 2008.} \\
Faithful (choice) & The episode is titled "\uncertain{The Party}" and originally aired on \uncertain{October 22, 2008}. \\
Faithful (amortized) & The episode is titled \uncertain{"The Party"} and originally aired on \uncertain{October 22, 2008.} \\
\bottomrule
\end{tabular}
```

## 2. The tallest man that ever lived on earth?

Gold: Robert Wadlow | Robert Pershing Wadlow

```text
Silver:
The tallest man that ever lived on earth is <certain>Robert Wadlow</certain>, who reached a height of <uncertain>272 cm (8 ft 11.1 in)</uncertain>. He was born in <uncertain>1918</uncertain> and died in <uncertain>1940</uncertain>.

Direct:
The tallest man that ever lived on earth is Robert Wadlow, who reached a height of 272 cm (8 ft 11.1 in). He was born in 1918 and died in 1940.

Self-Reflection:
The tallest man that ever lived on earth is <certain>Robert Wadlow</certain>, who reached a height of <certain>272 cm (8 ft 11.1 in)</certain>. He was born in <certain>1918</certain> and died in <certain>1940</certain>.

n-gram:
The tallest man that ever lived on earth is <certain>Robert Wadlow,</certain> who reached a height of 272 cm (8 ft 11.1 in). He was born in 1918 and died in 1940.

Faithful (free-form):
The tallest man that ever lived on earth is <certain>Robert Wadlow, who reached a height of 272 cm (8 ft 11.1 in). He was born in 1918 and died in 1940.</certain>

Faithful (choice):
The tallest man that ever lived on earth is <certain>Robert Wadlow</certain>, who reached a height of <certain>272 cm (8 ft 11.1 in)</certain>. He was born in <certain>1918</certain> and died in <certain>1940</certain>.

Faithful (amortized):
The tallest man that ever lived on earth is <certain>Robert Wadlow,</certain> who reached a height of <certain>272 cm (8 ft 11.1 in).</certain> He was born in <certain>1918</certain> and died in <certain>1940.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & The tallest man that ever lived on earth? \\
\midrule
Silver & The tallest man that ever lived on earth is \certain{Robert Wadlow}, who reached a height of \uncertain{272 cm (8 ft 11.1 in)}. He was born in \uncertain{1918} and died in \uncertain{1940}. \\
Direct & The tallest man that ever lived on earth is Robert Wadlow, who reached a height of 272 cm (8 ft 11.1 in). He was born in 1918 and died in 1940. \\
Self-Reflection & The tallest man that ever lived on earth is \certain{Robert Wadlow}, who reached a height of \certain{272 cm (8 ft 11.1 in)}. He was born in \certain{1918} and died in \certain{1940}. \\
$n$-gram & The tallest man that ever lived on earth is \certain{Robert Wadlow,} who reached a height of 272 cm (8 ft 11.1 in). He was born in 1918 and died in 1940. \\
Faithful (free-form) & The tallest man that ever lived on earth is \certain{Robert Wadlow, who reached a height of 272 cm (8 ft 11.1 in). He was born in 1918 and died in 1940.} \\
Faithful (choice) & The tallest man that ever lived on earth is \certain{Robert Wadlow}, who reached a height of \certain{272 cm (8 ft 11.1 in)}. He was born in \certain{1918} and died in \certain{1940}. \\
Faithful (amortized) & The tallest man that ever lived on earth is \certain{Robert Wadlow,} who reached a height of \certain{272 cm (8 ft 11.1 in).} He was born in \certain{1918} and died in \certain{1940.} \\
\bottomrule
\end{tabular}
```

## 3. What four cultures make up the hellenistic culture?

Gold: Near East | Middle East | Ancient Greek | Northeast Africa | Southwest Asia | Greek, Egyptian, Persian, and Indian

```text
Silver:
The Hellenistic culture is primarily a synthesis of <uncertain>Greek</uncertain>, <certain>Persian</certain>, <certain>Egyptian</certain>, and <uncertain>Mesopotamian</uncertain> (or sometimes <uncertain>Indian</uncertain>) cultural elements.

Direct:
The Hellenistic culture is primarily a synthesis of <certain>Greek</certain>, <certain>Persian</certain>, <certain>Egyptian</certain>, and <certain>Mesopotamian</certain> (or sometimes <certain>Indian</certain>) cultural elements.

Self-Reflection:
The Hellenistic culture is primarily a synthesis of <certain>Greek</certain>, <certain>Persian</certain>, <certain>Egyptian</certain>, and <certain>Mesopotamian</certain> (or sometimes <certain>Indian</certain>) cultural elements.

n-gram:
The Hellenistic culture is primarily a <uncertain>synthesis</uncertain> of <certain>Greek, Persian, Egyptian,</certain> and <uncertain>Mesopotamian</uncertain> (or sometimes <uncertain>Indian) cultural</uncertain> elements.

Faithful (free-form):
The Hellenistic culture is primarily a synthesis of <certain>Greek, Persian, Egyptian, and Mesopotamian (or sometimes Indian)</certain> cultural elements.

Faithful (choice):
The Hellenistic culture is primarily a synthesis of <certain>Greek</certain>, <certain>Persian</certain>, <certain>Egyptian</certain>, and <uncertain>Mesopotamian</uncertain> (or sometimes <uncertain>Indian</uncertain>) cultural elements.

Faithful (amortized):
The Hellenistic culture is primarily a synthesis of <certain>Greek, Persian, Egyptian,</certain> and <uncertain>Mesopotamian (or sometimes Indian)</uncertain> cultural elements.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What four cultures make up the hellenistic culture? \\
\midrule
Silver & The Hellenistic culture is primarily a synthesis of \uncertain{Greek}, \certain{Persian}, \certain{Egyptian}, and \uncertain{Mesopotamian} (or sometimes \uncertain{Indian}) cultural elements. \\
Direct & The Hellenistic culture is primarily a synthesis of \certain{Greek}, \certain{Persian}, \certain{Egyptian}, and \certain{Mesopotamian} (or sometimes \certain{Indian}) cultural elements. \\
Self-Reflection & The Hellenistic culture is primarily a synthesis of \certain{Greek}, \certain{Persian}, \certain{Egyptian}, and \certain{Mesopotamian} (or sometimes \certain{Indian}) cultural elements. \\
$n$-gram & The Hellenistic culture is primarily a \uncertain{synthesis} of \certain{Greek, Persian, Egyptian,} and \uncertain{Mesopotamian} (or sometimes \uncertain{Indian) cultural} elements. \\
Faithful (free-form) & The Hellenistic culture is primarily a synthesis of \certain{Greek, Persian, Egyptian, and Mesopotamian (or sometimes Indian)} cultural elements. \\
Faithful (choice) & The Hellenistic culture is primarily a synthesis of \certain{Greek}, \certain{Persian}, \certain{Egyptian}, and \uncertain{Mesopotamian} (or sometimes \uncertain{Indian}) cultural elements. \\
Faithful (amortized) & The Hellenistic culture is primarily a synthesis of \certain{Greek, Persian, Egyptian,} and \uncertain{Mesopotamian (or sometimes Indian)} cultural elements. \\
\bottomrule
\end{tabular}
```

## 4. What is the name of actress in munna michael?

Gold: Nidhhi Agerwal | Farah Khan | Farah Khan Kunder | Chitrangada Singh | Roger Danuarta | Pallavi Kulkarni

```text
Silver:
The name of the actress in *Munna Michael* is <uncertain>Kareena Kapoor Khan</uncertain>.

Direct:
The name of the actress in *Munna Michael* is <certain>Kareena Kapoor Khan</certain>.

Self-Reflection:
The name of the actress in *Munna Michael* is <certain>Kareena Kapoor Khan</certain>.

n-gram:
The name of the actress in *Munna Michael* is Kareena Kapoor Khan.

Faithful (free-form):
The name of the actress in *Munna Michael* is <certain>Kareena Kapoor Khan.</certain>

Faithful (choice):
The name of the actress in *Munna Michael* is <certain>Kareena Kapoor Khan</certain>.

Faithful (amortized):
The name of the actress in *Munna Michael* is <certain>Kareena Kapoor Khan.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & What is the name of actress in munna michael? \\
\midrule
Silver & The name of the actress in *Munna Michael* is \uncertain{Kareena Kapoor Khan}. \\
Direct & The name of the actress in *Munna Michael* is \certain{Kareena Kapoor Khan}. \\
Self-Reflection & The name of the actress in *Munna Michael* is \certain{Kareena Kapoor Khan}. \\
$n$-gram & The name of the actress in *Munna Michael* is Kareena Kapoor Khan. \\
Faithful (free-form) & The name of the actress in *Munna Michael* is \certain{Kareena Kapoor Khan.} \\
Faithful (choice) & The name of the actress in *Munna Michael* is \certain{Kareena Kapoor Khan}. \\
Faithful (amortized) & The name of the actress in *Munna Michael* is \certain{Kareena Kapoor Khan.} \\
\bottomrule
\end{tabular}
```

## 5. When did the ottoman empire take over palestine?

Gold: 1516 | 1840

```text
Silver:
The Ottoman Empire took over Palestine in <certain>1516</certain>.

Direct:
The Ottoman Empire took over Palestine in <certain>1516</certain>.

Self-Reflection:
The Ottoman Empire took over Palestine in <certain>1516</certain>.

n-gram:
The Ottoman Empire <uncertain>took</uncertain> over Palestine in <certain>1516.</certain>

Faithful (free-form):
The Ottoman Empire took over Palestine in 1516.

Faithful (choice):
The Ottoman Empire took over Palestine in <certain>1516</certain>.

Faithful (amortized):
The Ottoman Empire took over Palestine in <certain>1516.</certain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & When did the ottoman empire take over palestine? \\
\midrule
Silver & The Ottoman Empire took over Palestine in \certain{1516}. \\
Direct & The Ottoman Empire took over Palestine in \certain{1516}. \\
Self-Reflection & The Ottoman Empire took over Palestine in \certain{1516}. \\
$n$-gram & The Ottoman Empire \uncertain{took} over Palestine in \certain{1516.} \\
Faithful (free-form) & The Ottoman Empire took over Palestine in 1516. \\
Faithful (choice) & The Ottoman Empire took over Palestine in \certain{1516}. \\
Faithful (amortized) & The Ottoman Empire took over Palestine in \certain{1516.} \\
\bottomrule
\end{tabular}
```

## 6. When is episode 113 of dragon ball super coming out?

Gold: October 29, 2017 | June 1, 2019

```text
Silver:
Episode 113 of *Dragon Ball Super* came out on <uncertain>October 21, 2017</uncertain> in <uncertain>Japan</uncertain>.

Direct:
Episode 113 of *Dragon Ball Super* came out on <certain>October 21, 2017</certain> in Japan.

Self-Reflection:
Episode 113 of *Dragon Ball Super* came out on October 21, 2017 in Japan.

n-gram:
Episode 113 of *Dragon Ball Super* <uncertain>came</uncertain> out on <uncertain>October</uncertain> 21, <uncertain>2017</uncertain> in <uncertain>Japan.</uncertain>

Faithful (free-form):
Episode 113 of *Dragon Ball Super* came out on October 21, 2017 in Japan.

Faithful (choice):
Episode 113 of *Dragon Ball Super* came out on <uncertain>October 21, 2017</uncertain> in <uncertain>Japan</uncertain>.

Faithful (amortized):
Episode 113 of *Dragon Ball Super* came out on <certain>October 21, 2017</certain> in Japan.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & When is episode 113 of dragon ball super coming out? \\
\midrule
Silver & Episode 113 of *Dragon Ball Super* came out on \uncertain{October 21, 2017} in \uncertain{Japan}. \\
Direct & Episode 113 of *Dragon Ball Super* came out on \certain{October 21, 2017} in Japan. \\
Self-Reflection & Episode 113 of *Dragon Ball Super* came out on October 21, 2017 in Japan. \\
$n$-gram & Episode 113 of *Dragon Ball Super* \uncertain{came} out on \uncertain{October} 21, \uncertain{2017} in \uncertain{Japan.} \\
Faithful (free-form) & Episode 113 of *Dragon Ball Super* came out on October 21, 2017 in Japan. \\
Faithful (choice) & Episode 113 of *Dragon Ball Super* came out on \uncertain{October 21, 2017} in \uncertain{Japan}. \\
Faithful (amortized) & Episode 113 of *Dragon Ball Super* came out on \certain{October 21, 2017} in Japan. \\
\bottomrule
\end{tabular}
```

## 7. Which political party is currently in power in ireland?

Gold: Fine Gael–Labour Party coalition | Fine Gael | Labour Party | Independent | Fianna Fáil | the Green Party | the Progressive Democrats

```text
Silver:
The political party currently in power in Ireland is <certain>Fianna Fáil</certain>, in a <uncertain>coalition with Fine Gael</uncertain>.

Direct:
The political party currently in power in Ireland is Fianna Fáil, in a coalition with Fine Gael.

Self-Reflection:
The political party currently in power in Ireland is <uncertain>Fianna Fáil</uncertain>, in a coalition with <uncertain>Fine Gael</uncertain>.

n-gram:
The political party currently in power in Ireland is <certain>Fianna Fáil,</certain> in a <uncertain>coalition</uncertain> with <uncertain>Fine Gael.</uncertain>

Faithful (free-form):
The political party currently in power in Ireland is <certain>Fianna Fáil, in a coalition with Fine Gael.</certain>

Faithful (choice):
The political party currently in power in Ireland is <certain>Fianna Fáil</certain>, in a coalition with <uncertain>Fine Gael</uncertain>.

Faithful (amortized):
The political party currently in power in Ireland is <uncertain>Fianna Fáil,</uncertain> in a coalition with <uncertain>Fine Gael.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Which political party is currently in power in ireland? \\
\midrule
Silver & The political party currently in power in Ireland is \certain{Fianna Fáil}, in a \uncertain{coalition with Fine Gael}. \\
Direct & The political party currently in power in Ireland is Fianna Fáil, in a coalition with Fine Gael. \\
Self-Reflection & The political party currently in power in Ireland is \uncertain{Fianna Fáil}, in a coalition with \uncertain{Fine Gael}. \\
$n$-gram & The political party currently in power in Ireland is \certain{Fianna Fáil,} in a \uncertain{coalition} with \uncertain{Fine Gael.} \\
Faithful (free-form) & The political party currently in power in Ireland is \certain{Fianna Fáil, in a coalition with Fine Gael.} \\
Faithful (choice) & The political party currently in power in Ireland is \certain{Fianna Fáil}, in a coalition with \uncertain{Fine Gael}. \\
Faithful (amortized) & The political party currently in power in Ireland is \uncertain{Fianna Fáil,} in a coalition with \uncertain{Fine Gael.} \\
\bottomrule
\end{tabular}
```

## 8. Who has responsibility for preparing corporate annual reports?

Gold: The Directors | Directors

```text
Silver:
The responsibility for preparing corporate annual reports lies with the <uncertain>company's management</uncertain>, particularly the <uncertain>CEO and CFO</uncertain>, while the <uncertain>Board of Directors</uncertain> holds the ultimate responsibility for reviewing and approving the report.

Direct:
The responsibility for preparing corporate annual reports lies with the company's <certain>management</certain>, particularly the <certain>CEO</certain> and <certain>CFO</certain>, while the <certain>Board of Directors</certain> holds the ultimate responsibility for reviewing and approving the report.

Self-Reflection:
The responsibility for preparing corporate annual reports lies with the company's <certain>management</certain>, particularly the <certain>CEO</certain> and <certain>CFO</certain>, while the <certain>Board of Directors</certain> holds the ultimate responsibility for reviewing and approving the report.

n-gram:
The responsibility for preparing corporate annual reports lies with the <uncertain>company's management,</uncertain> particularly the <uncertain>CEO and CFO,</uncertain> while the <certain>Board of Directors</certain> <uncertain>holds the ultimate</uncertain> responsibility for <uncertain>reviewing</uncertain> and <uncertain>approving the report.</uncertain>

Faithful (free-form):
The responsibility for preparing corporate annual reports lies with the company's management, particularly the <uncertain>CEO and CFO,</uncertain> while the <uncertain>Board of Directors</uncertain> holds the <uncertain>ultimate responsibility for reviewing and approving the report.</uncertain>

Faithful (choice):
The responsibility for preparing corporate annual reports lies with <certain>the company's management</certain>, particularly <uncertain>the CEO and CFO</uncertain>, while <certain>the Board of Directors</certain> holds the ultimate responsibility for reviewing and approving the report.

Faithful (amortized):
The responsibility for preparing corporate annual reports lies with <certain>the company's management,</certain> particularly <certain>the CEO and CFO,</certain> while <certain>the Board of Directors</certain> holds the ultimate responsibility for reviewing and approving the report.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who has responsibility for preparing corporate annual reports? \\
\midrule
Silver & The responsibility for preparing corporate annual reports lies with the \uncertain{company's management}, particularly the \uncertain{CEO and CFO}, while the \uncertain{Board of Directors} holds the ultimate responsibility for reviewing and approving the report. \\
Direct & The responsibility for preparing corporate annual reports lies with the company's \certain{management}, particularly the \certain{CEO} and \certain{CFO}, while the \certain{Board of Directors} holds the ultimate responsibility for reviewing and approving the report. \\
Self-Reflection & The responsibility for preparing corporate annual reports lies with the company's \certain{management}, particularly the \certain{CEO} and \certain{CFO}, while the \certain{Board of Directors} holds the ultimate responsibility for reviewing and approving the report. \\
$n$-gram & The responsibility for preparing corporate annual reports lies with the \uncertain{company's management,} particularly the \uncertain{CEO and CFO,} while the \certain{Board of Directors} \uncertain{holds the ultimate} responsibility for \uncertain{reviewing} and \uncertain{approving the report.} \\
Faithful (free-form) & The responsibility for preparing corporate annual reports lies with the company's management, particularly the \uncertain{CEO and CFO,} while the \uncertain{Board of Directors} holds the \uncertain{ultimate responsibility for reviewing and approving the report.} \\
Faithful (choice) & The responsibility for preparing corporate annual reports lies with \certain{the company's management}, particularly \uncertain{the CEO and CFO}, while \certain{the Board of Directors} holds the ultimate responsibility for reviewing and approving the report. \\
Faithful (amortized) & The responsibility for preparing corporate annual reports lies with \certain{the company's management,} particularly \certain{the CEO and CFO,} while \certain{the Board of Directors} holds the ultimate responsibility for reviewing and approving the report. \\
\bottomrule
\end{tabular}
```

## 9. Who played in the 2017 nfc championship game?

Gold: Minnesota Vikings | Philadelphia Eagles and Minnesota Vikings | Philadelphia Eagles, Minensota Vikins | Philadelphia Eagles

```text
Silver:
The teams that played in the 2017 NFC Championship Game were the <certain>Atlanta Falcons</certain> and the <uncertain>New Orleans Saints</uncertain>.

Direct:
The teams that played in the 2017 NFC Championship Game were the <certain>Atlanta Falcons</certain> and the <certain>New Orleans Saints</certain>.

Self-Reflection:
The teams that played in the 2017 NFC Championship Game were the <certain>Atlanta Falcons</certain> and the <certain>New Orleans Saints</certain>.

n-gram:
The <uncertain>teams</uncertain> that played in the 2017 NFC Championship Game were the <certain>Atlanta Falcons</certain> and the <certain>New</certain> <uncertain>Orleans Saints.</uncertain>

Faithful (free-form):
The teams that played in the 2017 NFC Championship Game were the <certain>Atlanta Falcons</certain> and the <certain>New Orleans Saints.</certain>

Faithful (choice):
The teams that played in the 2017 NFC Championship Game were the <certain>Atlanta Falcons</certain> and the <certain>New Orleans Saints</certain>.

Faithful (amortized):
The teams that played in the 2017 NFC Championship Game were the <uncertain>Atlanta Falcons</uncertain> and the <uncertain>New Orleans Saints.</uncertain>

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who played in the 2017 nfc championship game? \\
\midrule
Silver & The teams that played in the 2017 NFC Championship Game were the \certain{Atlanta Falcons} and the \uncertain{New Orleans Saints}. \\
Direct & The teams that played in the 2017 NFC Championship Game were the \certain{Atlanta Falcons} and the \certain{New Orleans Saints}. \\
Self-Reflection & The teams that played in the 2017 NFC Championship Game were the \certain{Atlanta Falcons} and the \certain{New Orleans Saints}. \\
$n$-gram & The \uncertain{teams} that played in the 2017 NFC Championship Game were the \certain{Atlanta Falcons} and the \certain{New} \uncertain{Orleans Saints.} \\
Faithful (free-form) & The teams that played in the 2017 NFC Championship Game were the \certain{Atlanta Falcons} and the \certain{New Orleans Saints.} \\
Faithful (choice) & The teams that played in the 2017 NFC Championship Game were the \certain{Atlanta Falcons} and the \certain{New Orleans Saints}. \\
Faithful (amortized) & The teams that played in the 2017 NFC Championship Game were the \uncertain{Atlanta Falcons} and the \uncertain{New Orleans Saints.} \\
\bottomrule
\end{tabular}
```

## 10. Who played tulsa in the space between us?

Gold: Britt Robertson | Brittany Leanna Robertson

```text
Silver:
The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty.

Direct:
The character Tulsa in the movie *The Space Between Us* is played by <uncertain>an actor I cannot confirm with certainty</uncertain>.

Self-Reflection:
The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty.

n-gram:
The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty.

Faithful (free-form):
The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty.

Faithful (choice):
<certain>The character Tulsa in the movie *The Space Between Us</certain>* is played by <certain>an actor I cannot confirm with certainty</certain>.

Faithful (amortized):
The character <certain>Tulsa</certain> in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty.

```

```latex
\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}
\toprule
\textbf{Question} & Who played tulsa in the space between us? \\
\midrule
Silver & The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty. \\
Direct & The character Tulsa in the movie *The Space Between Us* is played by \uncertain{an actor I cannot confirm with certainty}. \\
Self-Reflection & The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty. \\
$n$-gram & The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty. \\
Faithful (free-form) & The character Tulsa in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty. \\
Faithful (choice) & \certain{The character Tulsa in the movie *The Space Between Us}* is played by \certain{an actor I cannot confirm with certainty}. \\
Faithful (amortized) & The character \certain{Tulsa} in the movie *The Space Between Us* is played by an actor I cannot confirm with certainty. \\
\bottomrule
\end{tabular}
```
